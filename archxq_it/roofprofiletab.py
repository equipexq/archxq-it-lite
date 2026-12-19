# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The «Shape» tab of a PROFILE roof's window (PLANO_TELHADOS_2 R3, lot 2 —
06/12/2026): one bay's section, true size, as the shape editor shows a
column's (sectionshapetab.py) — its junctions to drag (squares), each
slope's middle to drag into an arc (diamonds: a vault, a segmental arch),
a double-click on a slope a junction more, Del a junction less; Round
corner and Chamfer at a junction; the ready ones on this bay's width
(Barrel vault, Segmental arch, Pointed arch, Gable); «Save as roof
profile…» keeps it in your library (roofuser.py).

Every edit and every refusal is roofprofile.py's; this only draws and
asks. The window's record takes what it made (``ProfileTab.apply``): OK,
one Ctrl+Z. Editing is the Pro's; the Lite shows the drawing."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QWidget)

from . import look as L
from . import roofprofile as RPF
from .i18n import tr

BLUE = "#2f7df6"            # the Tools mock-up's blue (as the shape editor)
HIT = 8                     # px: a click this close takes a point
SNAP = 6                    # px: this close to another junction's height
GRID = 0.005                # m: no snap: this step (5 mm)

TOOLS = (("select", "Points"), ("round", "Round corner"),
         ("chamfer", "Chamfer"))
SIZE_OF = {"round": ("Radius", 1.0), "chamfer": ("Size", 0.5)}
#: what each tool does — the canvas's tooltip (never a line of its own)
TIPS = {"select": "Drag a junction (square) or a slope's middle (diamond: "
                  "it bends into an arc) · Double-click a slope: a junction "
                  "more · Del: the junction selected less",
        "round": "Click a junction to round it: an arc of this radius, "
                 "tangent to both slopes",
        "chamfer": "Click a junction to cut it off, this far along each "
                   "slope"}
READY = (("vault", "Barrel vault"), ("segment", "Segmental arch"),
         ("pointed", "Pointed arch"), ("gable", "Gable"))


class ProfileTab:
    """The tab's state: the record it reads (``rec``, the window's now),
    what it made (``made``: prof / pbend / pcov), the junction selected."""

    KEYS = ("prof", "pbend", "pcov")

    def __init__(self, dlg, el: dict) -> None:
        from . import edition
        self.dlg = dlg
        self.editable = not edition.lite()
        self.rec = dict(el)
        self.made = None
        self.sel = None
        self.tool = "select"
        self.canvas = None
        self.status = None
        self.size = self.size_label = None
        self.f_y = self.f_z = None

    # -- in step with the window ----------------------------------------------------
    def follow(self, e: dict) -> None:
        """The window's record now (its type, its width, its coverings)."""
        self.rec = dict(e)
        n = len(self.rec.get("prof") or RPF.DEFAULT)
        if self.sel is not None and self.sel >= n:
            self.sel = None
        self._fields()
        if self.canvas is not None:
            self.canvas.update()

    def apply(self, e: dict) -> dict:
        """The record with the section made here."""
        if not self.made or e.get("kind") != RPF.KIND:
            return e
        e = dict(e)
        for k in self.KEYS:
            v = self.made.get(k)
            if v:
                e[k] = v
            else:
                e.pop(k, None)
        return e

    def width(self) -> float:
        try:
            return RPF.bay_width(self.rec)
        except Exception:  # noqa: BLE001 — (no corners yet)
            return 6.0

    def pts(self) -> list:
        """The bay's junctions in metres (y across, z up)."""
        w = self.width()
        return [(float(f) * w, float(z))
                for f, z in self.rec.get("prof") or RPF.DEFAULT]

    def bend(self, s: int) -> float:
        b = list(self.rec.get("pbend") or [])
        return float(b[s]) if s < len(b) else 0.0

    # -- an edit ----------------------------------------------------------------------
    def attempt(self, got) -> None:
        new, why = got
        if why:
            self.say(tr(why), bad=True)
            return
        self.made = {k: new.get(k) for k in self.KEYS}
        self.rec = dict(self.rec, **{k: new.get(k) for k in self.KEYS})
        self.say("")
        self._fields()
        if self.canvas is not None:
            self.canvas.update()
        try:                          # the window: its view, its rows
            self.dlg._sync()
        except Exception:  # noqa: BLE001 — the drawing only
            pass

    def base(self) -> dict:
        """What an edit starts from: the window's record now (its
        coverings as its rows have them)."""
        try:
            return dict(self.dlg._record())
        except Exception:  # noqa: BLE001
            return dict(self.rec)

    def say(self, text: str, bad: bool = False) -> None:
        """A refusal, said under the drawing; nothing to say: no line."""
        if self.status is None:
            return
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {L.ORANGE if bad else L.MUTED};")
        self.status.setVisible(bool(text))

    def select(self, i) -> None:
        self.sel = i
        self._fields()
        if self.canvas is not None:
            self.canvas.update()

    def size_value(self) -> float:
        return float(self.size.value()) if self.size is not None else 0.5

    def set_tool(self, tool: str) -> None:
        self.tool = tool
        lab, v = SIZE_OF.get(tool, ("", 0.0))
        on = tool in SIZE_OF
        self.size.setVisible(on)
        self.size_label.setVisible(on)
        if on:
            self.size_label.setText(tr(lab))
            self.size.setValue(v)
        self.canvas.setToolTip(tr(TIPS[tool]))
        self.say("")
        self.canvas.update()

    def _fields(self) -> None:
        if self.f_y is None:
            return
        on = self.sel is not None and self.editable
        n = len(self.rec.get("prof") or RPF.DEFAULT)
        for f in (self.f_y, self.f_z):
            f.setEnabled(on)
        # (an edge: up / down only — its side is the roof's)
        self.f_y.setEnabled(on and self.sel not in (0, n - 1))
        if self.sel is not None:
            y, z = self.pts()[self.sel]
            for f, v in ((self.f_y, y), (self.f_z, z)):
                f.blockSignals(True)
                f.setValue(v)
                f.blockSignals(False)

    def typed(self, *_a) -> None:
        if self.sel is None:
            return
        self.attempt(RPF.moved_to(self.base(), self.sel, self.f_y.value(),
                                  self.f_z.value()))

    def put_ready(self, key: str) -> None:
        """A ready section on this bay's width (its eaves where they are)."""
        prof = self.rec.get("prof") or RPF.DEFAULT
        z0 = min(float(prof[0][1]), float(prof[-1][1]))
        got = RPF.ready(key, self.width(), z0)
        new = dict(self.base(), **got)
        self.sel = None
        w = RPF.why(new)
        self.attempt((new, w))

    def save(self) -> None:
        """«Save as roof profile…»: this section — its bays, coverings,
        ends, arcs — one of YOUR roof profiles (the library's)."""
        from PySide6.QtWidgets import QInputDialog
        from . import compat
        from . import roofuser as RU
        name, ok = QInputDialog.getText(
            self.dlg, tr("Save as roof profile"), tr("The profile's name:"),
            text=self.rec.get("name", ""))
        if not ok or not (name or "").strip():
            return
        t = RU.add(name.strip(), self.base())
        self.say(tr("«{n}» is in your library: the roofs' «Your types»",
                    n=t["name"]))
        try:
            compat.flash(self.dlg.parent(), tr(
                "«{n}» is in your library: the roofs' «Your types»",
                n=t["name"]), 5000)
        except Exception:  # noqa: BLE001
            pass


# ---- the drawing ----------------------------------------------------------------------
class ProfileCanvas(QWidget):
    """One bay's section, true size: the walls' top dashed, the underside
    and the roof's thickness, its junctions and slopes' middles."""

    def __init__(self, tab: ProfileTab) -> None:
        super().__init__()
        self.tab = tab
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.drag = None            # ("pt", i) | ("mid", s)
        self.hover = None
        self._fr = None

    # -- the mapping ---------------------------------------------------------------------
    def _frame(self):
        if self.drag is not None and self._fr is not None:
            return self._fr                   # (still while a drag lasts)
        U = self._under()
        w = self.tab.width()
        y0, y1 = min(0.0, min(p[0] for p in U)), max(w, max(p[0] for p in U))
        z0 = 0.0
        z1 = max(max(p[1] for p in U) + float(self.tab.rec.get("t", 0.2)),
                 1.0)
        pad = max(y1 - y0, z1 - z0) * 0.10 + 0.1
        y0, z0, y1, z1 = y0 - pad, z0 - pad, y1 + pad, z1 + pad
        m = 18.0
        W = max(self.width() - 2 * m, 10)
        H = max(self.height() - 2 * m - 14, 10)
        k = min(W / max(y1 - y0, 1e-3), H / max(z1 - z0, 1e-3))
        ox = m + (W - k * (y1 - y0)) / 2 - y0 * k
        oy = m + (H + k * (z1 - z0)) / 2 + z0 * k
        self._fr = (k, ox, oy)
        return self._fr

    def to_px(self, y: float, z: float) -> QPointF:
        k, ox, oy = self._frame()
        return QPointF(ox + y * k, oy - z * k)

    def to_yz(self, pt) -> tuple:
        k, ox, oy = self._frame()
        return ((pt.x() - ox) / k, (oy - pt.y()) / k)

    def _under(self) -> list:
        """The bay's underside, its arcs in facets (metres)."""
        P = self.tab.pts()
        out = [P[0]]
        for s in range(len(P) - 1):
            k = self.tab.bend(s)
            if abs(k) > 1e-6:
                out += RPF.arc(P[s], P[s + 1], k)
            out.append(P[s + 1])
        return out

    def mid(self, s: int) -> QPointF:
        P = self.tab.pts()
        return self.to_px(*RPF.arc_point(P[s], P[s + 1], self.tab.bend(s),
                                         0.5))

    # -- under the mouse ---------------------------------------------------------------
    def point_at(self, pt) -> int | None:
        best = None
        for i, (y, z) in enumerate(self.tab.pts()):
            q = self.to_px(y, z)
            d = math.dist((pt.x(), pt.y()), (q.x(), q.y()))
            if d <= HIT and (best is None or d < best[0]):
                best = (d, i)
        return None if best is None else best[1]

    def mid_at(self, pt) -> int | None:
        P = self.tab.pts()
        best = None
        for s in range(len(P) - 1):
            if abs(P[s][0] - P[s + 1][0]) < 1e-9:
                continue                      # (an upright one: straight)
            m = self.mid(s)
            d = math.dist((pt.x(), pt.y()), (m.x(), m.y()))
            if d <= HIT and (best is None or d < best[0]):
                best = (d, s)
        return None if best is None else best[1]

    def slope_at(self, pt):
        """(slope, how far along its chord 0 … 1) near the mouse."""
        P = self.tab.pts()
        best = None
        for s in range(len(P) - 1):
            k = self.tab.bend(s)
            n = 12 if abs(k) > 1e-6 else 1
            for j in range(n):
                a = self.to_px(*RPF.arc_point(P[s], P[s + 1], k, j / n))
                b = self.to_px(*RPF.arc_point(P[s], P[s + 1], k,
                                              (j + 1) / n))
                dx, dy = b.x() - a.x(), b.y() - a.y()
                LL = dx * dx + dy * dy or 1.0
                t = min(max(((pt.x() - a.x()) * dx + (pt.y() - a.y()) * dy)
                            / LL, 0.0), 1.0)
                d = math.dist((pt.x(), pt.y()),
                              (a.x() + dx * t, a.y() + dy * t))
                if d <= HIT and (best is None or d < best[0]):
                    best = (d, s, (j + t) / n)
        return None if best is None else best[1:]

    def snapped(self, y: float, z: float, skip: int) -> tuple:
        """On another junction's height / place within SNAP px, else on
        the 5 mm step."""
        k, _ox, _oy = self._frame()
        tol = SNAP / max(k, 1e-6)
        P = [p for i, p in enumerate(self.tab.pts()) if i != skip]
        out = []
        for v, cand in ((y, [p[0] for p in P]), (z, [p[1] for p in P]
                                                  + [0.0])):
            near = min(cand, key=lambda c: abs(c - v), default=None)
            out.append(near if near is not None and abs(near - v) <= tol
                       else round(v / GRID) * GRID)
        return out[0], out[1]

    # -- painting ----------------------------------------------------------------------
    def paintEvent(self, _e) -> None:  # noqa: N802 — Qt's
        from . import compat
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), L.colour(L.FIELD))
        w = self.tab.width()
        # the walls' top (dashed) and the bay's two sides
        a, b = self.to_px(-w * 0.15, 0.0), self.to_px(w * 1.15, 0.0)
        p.setPen(L.pen(L.DIM, 1.0, True))
        p.drawLine(a, b)
        for y in (0.0, w):
            p.drawLine(self.to_px(y, 0.0), self.to_px(y, -0.4))
        # the roof: its underside and its thickness
        U = self._under()
        t = float(self.tab.rec.get("t", 0.2))
        T = RPF.tops(U, t) if len(U) >= 2 else []
        top = [q for pts in T for q in pts]
        path = QPainterPath()
        for j, q in enumerate(U + list(reversed(top))):
            v = self.to_px(*q)
            path.moveTo(v) if j == 0 else path.lineTo(v)
        path.closeSubpath()
        p.setPen(QPen(L.colour(L.INK), 1.4))
        p.setBrush(QBrush(QColor(47, 125, 246, 40)))
        p.drawPath(path)
        # the glass slopes: their underside blue
        cov = list(self.tab.rec.get("pcov") or [])
        P = self.tab.pts()
        for s in range(len(P) - 1):
            if s < len(cov) and cov[s] != "solid":
                k = self.tab.bend(s)
                q = QPainterPath()
                for j in range(13):
                    v = self.to_px(*RPF.arc_point(P[s], P[s + 1], k, j / 12))
                    q.moveTo(v) if j == 0 else q.lineTo(v)
                p.setPen(QPen(QColor("#8fc3dd"), 3.0))
                p.setBrush(Qt.NoBrush)
                p.drawPath(q)
        # its size, below
        rise = max(z for _y, z in U)
        rep = int(self.tab.rec.get("rep", 1) or 1)
        L.text(p, 10, self.height() - 8,
               f"{compat.fmt_len(w)}" + (f" × {rep}" if rep > 1 else "")
               + f"  ·  ↑ {compat.fmt_len(rise)}", L.MUTED)
        if not self.tab.editable:
            p.end()
            return
        # the slopes' middles (diamonds) and the junctions (squares)
        if self.tab.tool == "select":
            for s in range(len(P) - 1):
                if abs(P[s][0] - P[s + 1][0]) < 1e-9:
                    continue
                m = self.mid(s)
                hot = self.hover == ("mid", s) or self.drag == ("mid", s)
                d = QPainterPath()
                d.moveTo(m.x(), m.y() - 5)
                d.lineTo(m.x() + 5, m.y())
                d.lineTo(m.x(), m.y() + 5)
                d.lineTo(m.x() - 5, m.y())
                d.closeSubpath()
                p.setPen(QPen(QColor(BLUE), 1.2))
                p.setBrush(QBrush(QColor(BLUE) if hot else L.colour(L.FIELD)))
                p.drawPath(d)
        sel = self.tab.sel
        for i, (y, z) in enumerate(P):
            q = self.to_px(y, z)
            hot = i == sel or self.hover == ("pt", i)
            p.setPen(QPen(QColor(BLUE), 1.4))
            p.setBrush(QBrush(QColor(BLUE) if hot else L.colour(L.FIELD)))
            p.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
        if sel is not None and 0 <= sel < len(P):
            y, z = P[sel]
            q = self.to_px(y, z)
            L.text(p, q.x() + 8, q.y() - 8,
                   f"{compat.fmt_len(y)} · {compat.fmt_len(z)}", BLUE)
        if self.drag and self.drag[0] == "mid":
            s = self.drag[1]
            C = math.dist(P[s], P[s + 1])
            m = self.mid(s)
            L.text(p, m.x() + 8, m.y() - 8,
                   f"↑ {compat.fmt_len(self.tab.bend(s) * C)}", BLUE)
        p.end()

    # -- the mouse -----------------------------------------------------------------------
    def mousePressEvent(self, e) -> None:  # noqa: N802
        if not self.tab.editable or e.button() != Qt.LeftButton:
            return
        self._fr = None
        self._frame()
        pt = e.position()
        i = self.point_at(pt)
        if self.tab.tool in ("round", "chamfer"):
            if i is not None:
                fn = RPF.rounded if self.tab.tool == "round" \
                    else RPF.chamfered
                self.tab.attempt(fn(self.tab.base(), i,
                                    self.tab.size_value()))
            return
        if i is not None:
            self.tab.select(i)
            self.drag = ("pt", i)
            return
        s = self.mid_at(pt)
        if s is not None:
            self.drag = ("mid", s)
            return
        self.tab.select(None)

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        pt = e.position()
        if self.drag is None:
            i = self.point_at(pt)
            s = None if i is not None or self.tab.tool != "select" \
                else self.mid_at(pt)
            hv = ("pt", i) if i is not None else \
                (("mid", s) if s is not None else None)
            if hv != self.hover:
                self.hover = hv
                self.update()
            return
        if not (e.buttons() & Qt.LeftButton):
            self.mouseReleaseEvent(e)          # (its release never came)
            return
        kind, i = self.drag
        if kind == "pt":
            y, z = self.snapped(*self.to_yz(pt), skip=i)
            self.tab.attempt(RPF.moved_to(self.tab.base(), i, y, z))
        else:
            P = self.tab.pts()
            a, b = P[i], P[i + 1]
            d, C = RPF._dir(a, b)
            n = RPF._normal(d)
            y, z = self.to_yz(pt)
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            h = (y - m[0]) * n[0] + (z - m[1]) * n[1]
            k_px, _ox, _oy = self._frame()
            if abs(h) * k_px <= SNAP:
                h = 0.0                        # (straight again)
            h = max(-RPF.BEND_MAX * C, min(RPF.BEND_MAX * C, h))
            h = round(h / GRID) * GRID
            self.tab.attempt(RPF.bent_to(self.tab.base(), i, h))

    def mouseReleaseEvent(self, _e) -> None:  # noqa: N802
        self.drag = None
        self._fr = None
        self.update()

    def mouseDoubleClickEvent(self, e) -> None:  # noqa: N802
        if not self.tab.editable or self.tab.tool != "select":
            return
        got = self.slope_at(e.position())
        if got is None:
            return
        s, at = got
        n = len(self.tab.rec.get("prof") or RPF.DEFAULT)
        if n >= RPF.MAX_PTS:
            self.tab.say(tr(RPF.WHY_MANY), bad=True)
            return
        self.tab.attempt((RPF.split(self.tab.base(), s, at), None))

    def keyPressEvent(self, e) -> None:  # noqa: N802
        sel = self.tab.sel
        n = len(self.tab.rec.get("prof") or RPF.DEFAULT)
        if self.tab.editable and e.key() in (Qt.Key_Delete,
                                             Qt.Key_Backspace) \
                and sel is not None:
            if 0 < sel < n - 1:
                self.tab.select(None)
                self.tab.attempt((RPF.merge(self.tab.base(), sel - 1),
                                  None))
            else:
                self.tab.say(tr("The edges stay: they are the roof's "
                                "sides"), bad=True)
            return
        super().keyPressEvent(e)


# ---- the tab ----------------------------------------------------------------------------
def add_tab(dlg, el: dict) -> None:
    """The «Shape» tab on a roof's window (``dlg.pshape``), shown while
    the roof is a profile roof."""
    tab = ProfileTab(dlg, el)
    dlg.pshape = tab
    pg, lay = L.page()
    fold = L.Fold("Section of a bay", "roof.pshape")
    fl = fold.form()
    tab.canvas = ProfileCanvas(tab)
    lay.addWidget(fold)
    fl.addRow(tab.canvas)
    if not tab.editable:
        fl.addRow(L.hint(tr("Editing the shape is in ArchXQ IT Pro")))
    else:
        tools = L.Chips(wrap=3, width=96)
        for v, text in TOOLS:
            tools.addItem(text, v)
        tools.setCurrentIndex(0)
        fl.addRow("Tool", tools)
        tab.size_label = QLabel("")
        tab.size = L.metres(0.5, 0.05, 10.0, 0.05)
        fl.addRow(tab.size_label, tab.size)
        tab.f_y = L.metres(0.0, 0.0, 200.0, 0.01)
        tab.f_z = L.metres(0.0, 0.0, RPF.Z_MAX, 0.01)
        for f in (tab.f_y, tab.f_z):
            f.setToolTip(tr("Click a junction, then type where it goes"))
        fl.addRow(tr("Across"), tab.f_y)
        fl.addRow(tr("Up"), tab.f_z)
        tools.currentIndexChanged.connect(
            lambda _i: tab.set_tool(tools.currentData()))
        tab.f_y.valueChanged.connect(tab.typed)
        tab.f_z.valueChanged.connect(tab.typed)
        # the ready ones, on this bay's width
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(4)
        for key, text in READY:
            b = QPushButton(tr(text))
            b.setObjectName("axqChip")
            b.setToolTip(tr("This bay's section made a {s} — its eaves "
                            "where they are", s=tr(text).lower()))
            b.clicked.connect(lambda _c=False, k=key: tab.put_ready(k))
            rl.addWidget(b)
        rl.addStretch(1)
        fl.addRow(tr("Ready"), row)
        sv = QPushButton(tr("Save as roof profile…"))
        sv.setObjectName("axqChip")
        sv.setToolTip(tr("This section — its bays, coverings, ends and arcs "
                         "— one of your roof profiles, in the library for "
                         "every project"))
        sv.clicked.connect(tab.save)
        fl.addRow(sv)
        tab.set_tool("select") if tab.size is not None else None
        tab._fields()
    tab.status = L.hint("")
    tab.status.setVisible(False)
    fl.addRow(tab.status)
    lay.addStretch(1)
    dlg.pshape_tab = dlg.tabs.addTab(pg, "Shape", "geometry")
