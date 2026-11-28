# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The REFERENCE GENERATOR (IMG · PDF) — its window and its painter
(PLANO_PLANTA_LIMPA.md). A tool of its own, apart from the documentation
(his rule, 26/11): opened from the Import / Export menu, right under the
import of a reference, and from a level's References.

The choices on the left, the page on the right changing with each click;
«Export…» writes a PDF (vector lines, the scale in its legend and its
title: it comes back into References at its size) or a PNG. The window
remembers the last choices (D6). The model is never touched.
"""
from __future__ import annotations

import json
import math
import os

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSettings, QSizeF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPageSize,
    QPainter,
    QPainterPath,
    QPdfWriter,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from . import compat
from . import look as L
from . import refgen as G
from .i18n import N_, tr

SETTINGS_KEY = "archxq/refgen"
TITLE = N_("Reference Generator")
MENU_TEXT = N_("Reference Generator (IMG · PDF)…")
#: the inks' names as shown (the keys are refgen.INKS')
INK_NAMES = {"black": N_("Black"), "white": N_("White"), "pink": N_("Pink"),
             "green": N_("Green"), "blue": N_("Blue"), "red": N_("Red")}
PREVIEW = (620, 470)            # the page's picture in the window (px)
MAX_PX = 10000                  # a PNG's longest side (an A0 at 300 dpi
                                # would be 14 000 px: the dpi comes down)


# ---- the painter (the preview, the PDF and the PNG alike) ---------------------------
class _Pen:
    """mm on paper → device pixels (``s`` px per mm)."""

    def __init__(self, s: float) -> None:
        self.s = s

    def pt(self, p) -> QPointF:
        return QPointF(p[0] * self.s, p[1] * self.s)


def _poly(pg, sx, pts) -> QPolygonF:
    return QPolygonF([sx.pt(G.to_page(pg, p)) for p in pts])


def paint(p: QPainter, drw: dict, pg: dict, opts: dict, s: float,
          project: str = "", back: bool = True) -> None:
    """One level on its page; ``s`` device pixels per mm of paper."""
    sx = _Pen(s)
    ink = QColor(G.ink(opts))
    wall_mm, rest_mm, dim_mm = G.LINES[opts.get("line", "normal")]
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    if back and opts.get("back") != "clear":
        p.fillRect(QRectF(0, 0, pg["w"] * s, pg["h"] * s),
                   QColor("#000000" if opts.get("back") == "black"
                          else "#ffffff"))

    def pen(mm, dash=False):
        q = QPen(ink, max(mm * s, 0.6))
        q.setCapStyle(Qt.FlatCap)
        q.setJoinStyle(Qt.MiterJoin)
        if dash:
            q.setDashPattern([4.0, 2.5])
        return q

    def line(a, b):
        p.drawLine(sx.pt(G.to_page(pg, a)), sx.pt(G.to_page(pg, b)))

    # --- the walls
    style = opts.get("walls", "outline")
    p.setPen(pen(wall_mm))
    for outer, holes in drw["walls"]:
        path = QPainterPath()
        path.addPolygon(_poly(pg, sx, list(outer) + [outer[0]]))
        for h in holes:
            path.addPolygon(_poly(pg, sx, list(h) + [h[0]]))
        path.setFillRule(Qt.OddEvenFill)
        p.setBrush(QBrush(ink) if style == "solid" else Qt.NoBrush)
        p.drawPath(path)
    if style == "hatch" and drw["walls"]:
        from shapely.geometry import Polygon
        polys = []
        for outer, holes in drw["walls"]:
            try:
                g = Polygon(outer, holes)
                polys.append(g if g.is_valid else g.buffer(0))
            except Exception:  # noqa: BLE001 — a broken piece: no hatch
                continue
        p.setPen(pen(rest_mm * 0.7))
        for a, b in G.hatch(polys, G.HATCH_MM / pg["k"]):
            line(a, b)
    p.setBrush(Qt.NoBrush)
    # --- the openings: their limits, or their symbols
    p.setPen(pen(rest_mm))
    for a, b in drw["jambs"] + drw["symbols"]:
        line(a, b)
    # --- columns (filled, as a plan draws them) and beams (dashed: above)
    for outer, holes in drw["columns"]:
        path = QPainterPath()
        path.addPolygon(_poly(pg, sx, list(outer) + [outer[0]]))
        for h in holes:
            path.addPolygon(_poly(pg, sx, list(h) + [h[0]]))
        path.setFillRule(Qt.OddEvenFill)
        p.setPen(pen(rest_mm))
        p.setBrush(QBrush(ink))
        p.drawPath(path)
    p.setBrush(Qt.NoBrush)
    p.setPen(pen(rest_mm, dash=True))
    for loop in drw["beams"]:
        p.drawPolygon(_poly(pg, sx, loop))
    # --- stairs and ramps
    p.setPen(pen(rest_mm))
    for loop in drw["stairs"]:
        p.drawPolygon(_poly(pg, sx, loop))
    for a, b in drw["stair_marks"]:
        line(a, b)
    # --- text: rooms, dimensions, the legend
    font = QFont("Arial")
    font.setPixelSize(max(int(round(G.TEXT_MM / 0.72 * s)), 6))
    p.setFont(font)
    p.setPen(QPen(ink))
    for x, y, name in drw["rooms"]:
        _text(p, sx.pt(G.to_page(pg, (x, y))), name, 0.0)
    _dims(p, drw["dims"], pg, sx, ink, dim_mm, s)
    if opts.get("legend", True) and pg.get("legend_y") is not None:
        p.setPen(QPen(ink))
        fm = p.fontMetrics()
        p.drawText(QPointF(G.MARGIN_MM * s, pg["legend_y"] * s
                           + fm.ascent() / 2.5),
                   G.legend(drw, pg, project))


def _text(p: QPainter, at: QPointF, s: str, angle: float,
          above: float = 0.0) -> None:
    """``s`` centred on ``at`` (``above`` px over it, on its own up),
    turned ``angle`` degrees."""
    fm = p.fontMetrics()
    w = fm.horizontalAdvance(s)
    p.save()
    p.translate(at)
    if angle:
        p.rotate(angle)
    p.drawText(QPointF(-w / 2, -above if above else fm.ascent() / 2.6), s)
    p.restore()


OUT = G.OUT_DIRS


def _dims(p, dims, pg, sx, ink, dim_mm, s) -> None:
    """The chains: the line, a 45° tick at each end, its extension lines
    (outside ones), the number over the line (vertical ones read from the
    right, as a plan's) — a row up or under it when its piece is too short
    (``refgen.tiers``)."""
    q = QPen(ink, max(dim_mm * s, 0.6))
    q.setCapStyle(Qt.FlatCap)
    on_page = [dict(d, a=G.to_page(pg, d["a"]), b=G.to_page(pg, d["b"]))
               for d in dims]
    lifts = G.tiers(on_page)
    for d, tier in zip(on_page, lifts):
        a, b = d["a"], d["b"]
        L_ = math.dist(a, b)
        if L_ < 1e-6:
            continue
        u = ((b[0] - a[0]) / L_, (b[1] - a[1]) / L_)
        if d["side"] in OUT:
            o = OUT[d["side"]]
            off = d["off"]
            la = (a[0] + o[0] * off, a[1] + o[1] * off)
            lb = (b[0] + o[0] * off, b[1] + o[1] * off)
            p.setPen(q)
            for e, f in ((a, la), (b, lb)):
                p.drawLine(sx.pt((e[0] + o[0] * 1.5, e[1] + o[1] * 1.5)),
                           sx.pt((f[0] + o[0] * 1.5, f[1] + o[1] * 1.5)))
        else:
            la, lb = a, b
        p.setPen(q)
        p.drawLine(sx.pt(la), sx.pt(lb))
        # the ticks: across the line at 45°
        n = (-u[1], u[0])
        t = ((u[0] + n[0]) * 0.75, (u[1] + n[1]) * 0.75)
        for c in (la, lb):
            p.drawLine(sx.pt((c[0] - t[0], c[1] - t[1])),
                       sx.pt((c[0] + t[0], c[1] + t[1])))
        mid = sx.pt(((la[0] + lb[0]) / 2, (la[1] + lb[1]) / 2))
        horiz = abs(u[0]) >= abs(u[1])
        p.setPen(QPen(ink))
        _text(p, mid, d["label"], 0.0 if horiz else -90.0,
              above=G.TIER_LIFT[tier] * s)


def render_png(path: str, drw: dict, pg: dict, opts: dict,
               project: str = "") -> int:
    """The level as a PNG at the chosen dpi (less if it would pass
    ``MAX_PX``): the dpi written."""
    dpi = int(opts.get("dpi", 300))
    longest = max(pg["w"], pg["h"]) / 25.4
    if longest * dpi > MAX_PX:
        dpi = int(MAX_PX / longest)
    s = dpi / 25.4
    w, h = max(int(round(pg["w"] * s)), 1), max(int(round(pg["h"] * s)), 1)
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    img.setDotsPerMeterX(int(round(dpi / 0.0254)))
    img.setDotsPerMeterY(int(round(dpi / 0.0254)))
    p = QPainter(img)
    try:
        paint(p, drw, pg, opts, s, project)
    finally:
        p.end()
    if not img.save(path, "PNG"):
        raise OSError(tr("could not write {f}", f=path))
    return dpi


def render_pdf(path: str, drawings: list, pg: dict, opts: dict,
               project: str = "") -> None:
    """Every level a page of ONE PDF, all in the same frame — vector
    lines, the scale in the legend and in the title (D5)."""
    pdf = QPdfWriter(path)
    pdf.setPageSize(QPageSize(QSizeF(pg["w"], pg["h"]),
                              QPageSize.Millimeter, "ArchXQ reference",
                              QPageSize.ExactMatch))
    pdf.setPageMargins(QMarginsF(0, 0, 0, 0))
    pdf.setResolution(1200)
    pdf.setTitle(G.title(drawings[0], pg, project))
    pdf.setCreator("ArchXQ IT — Reference Generator")
    s = 1200 / 25.4
    # (a PDF page is white already: a white fill would come back from the
    # References as four lines round the page — only a black one is drawn)
    back = opts.get("back") == "black"
    p = QPainter(pdf)
    try:
        for i, drw in enumerate(drawings):
            if i:
                pdf.newPage()
            paint(p, drw, pg, opts, s, project, back=back)
    finally:
        p.end()


# ---- the window ---------------------------------------------------------------------
def load_choices() -> dict:
    try:
        raw = QSettings().value(SETTINGS_KEY, "")
        return G.options(json.loads(raw) if raw else None)
    except Exception:  # noqa: BLE001 — the defaults then
        return G.options(None)


def save_choices(opts: dict) -> None:
    QSettings().setValue(SETTINGS_KEY, json.dumps(opts))


class ReferenceGenerator(QDialog):
    """The modal window: the choices, the page, «Export…»."""

    def __init__(self, ui, level_id: str | None = None) -> None:
        super().__init__(ui.window)
        self.ui = ui
        self.setWindowTitle(tr(TITLE))
        L.dress(self)
        doc = ui.doc()
        self.doc = doc
        self.levels = [lv for lv in doc.get("levels") or []]
        here = level_id
        if here is None:
            try:
                here = self.levels[ui.floor]["id"]
            except Exception:  # noqa: BLE001 — the first one
                here = self.levels[0]["id"] if self.levels else None
        self.here = here
        self.opts = load_choices()
        self.chosen = {here} if here else set()
        self._cache: dict = {}
        self._soon = QTimer(self)
        self._soon.setSingleShot(True)
        self._soon.setInterval(60)
        self._soon.timeout.connect(self.redraw)

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(6)
        sc, lay = L.page()
        sc.setMinimumWidth(380)
        left.addWidget(sc, 1)
        root.addLayout(left, 0)
        right = QVBoxLayout()
        right.setSpacing(6)
        self.pic = QLabel()
        self.pic.setFixedSize(*PREVIEW)
        self.pic.setAlignment(Qt.AlignCenter)
        self.pic.setStyleSheet("background: #2a2d32; border: 1px solid #3a3f45;")
        right.addWidget(self.pic)
        self.note = QLabel("")
        self.note.setObjectName("axqHint")
        self.note.setWordWrap(True)
        self.note.setFixedWidth(PREVIEW[0])
        right.addWidget(self.note)
        self.warn = QLabel("")
        self.warn.setWordWrap(True)
        self.warn.setFixedWidth(PREVIEW[0])
        self.warn.setStyleSheet("color: #ffc27a;")
        right.addWidget(self.warn)
        right.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Export…"))
        L.ok_button(bb)
        bb.button(QDialogButtonBox.Ok).setText(tr("Export…"))
        bb.accepted.connect(self.export)
        bb.rejected.connect(self.reject)
        right.addWidget(bb)
        root.addLayout(right, 1)
        self._build(lay)
        lay.addStretch(1)
        self.redraw()

    # -- the choices ------------------------------------------------------------
    def _chips(self, form, label, key, items, tip=""):
        c = L.chips([(v, tr(t)) for v, t in items], self.opts.get(key),
                    tip=tr(tip) if tip else "")
        c.currentIndexChanged.connect(
            lambda _i, k=key, w=c: self._set(k, w.currentData()))
        form.addRow(tr(label), c) if label else form.addRow(c)
        return c

    def _check(self, box, text, key, tip=""):
        b = QCheckBox(tr(text))
        b.setChecked(bool(self.opts.get(key)))
        if tip:
            b.setToolTip(tr(tip))
        b.toggled.connect(lambda on, k=key: self._set(k, bool(on)))
        box.addWidget(b)
        return b

    def _build(self, lay) -> None:
        # the levels
        f = L.Fold(tr("Levels"), "refgen.levels")
        form = f.form()
        self.c_levels = self._chips(form, "", "levels", (
            ("this", N_("This level")), ("all", N_("All levels")),
            ("chosen", N_("Choose…"))))
        self.list = QListWidget()
        self.list.setMaximumHeight(120)
        for lv in self.levels:
            it = QListWidgetItem(lv["name"])
            it.setData(Qt.UserRole, lv["id"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if lv["id"] in self.chosen
                             else Qt.Unchecked)
            self.list.addItem(it)
        self.list.itemChanged.connect(self._picked)
        f.box.addWidget(self.list)
        self.list.setVisible(self.opts["levels"] == "chosen")
        f.box.addWidget(L.hint(tr(
            "Several levels: the same frame on every page — they lie "
            "exactly on each other.")))
        lay.addWidget(f)
        # what comes in
        f = L.Fold(tr("What comes in"), "refgen.what")
        form = f.form()
        self._chips(form, "", "what", (
            ("walls", N_("Walls only")),
            ("limits", N_("+ openings (limits)")),
            ("symbols", N_("+ doors and windows"))),
            tip=N_("Limits: each door and window as its two jambs across "
                   "the wall — nothing more"))
        self._check(f.box, N_("Columns and beams"), "columns")
        self._check(f.box, N_("Stairs and ramps"), "stairs")
        self._check(f.box, N_("Room names"), "rooms")
        lay.addWidget(f)
        # the walls
        f = L.Fold(tr("Walls"), "refgen.walls")
        form = f.form()
        self._chips(form, "", "walls", (
            ("outline", N_("Outline")), ("solid", N_("Solid")),
            ("hatch", N_("Hatched"))),
            tip=N_("Solid: the openings' limits are not seen on it"))
        lay.addWidget(f)
        # dimensions
        f = L.Fold(tr("Dimensions"), "refgen.dims")
        form = f.form()
        self._chips(form, "", "dims", (
            ("none", N_("None")), ("total", N_("Overall")),
            ("outside", N_("Outside")), ("inside", N_("+ inside"))))
        lay.addWidget(f)
        # the look
        f = L.Fold(tr("Colour"), "refgen.look")
        form = f.form()
        self.c_ink = self._chips(form, N_("Ink"), "ink", tuple(
            (k, INK_NAMES[k]) for k, _c in G.INKS) + (
            ("custom", N_("Other…")),))
        self._chips(form, N_("Background"), "back", (
            ("white", N_("White")), ("clear", N_("Clear")),
            ("black", N_("Black"))))
        self._chips(form, N_("Lines"), "line", (
            ("fine", N_("Fine")), ("normal", N_("Normal")),
            ("heavy", N_("Heavy"))))
        lay.addWidget(f)
        # the file
        f = L.Fold(tr("File"), "refgen.file")
        form = f.form()
        self._chips(form, N_("Format"), "format", (
            ("pdf", "PDF"), ("png", "PNG")),
            tip=N_("PDF: vector lines, and it comes back into References "
                   "at its scale. PNG: a picture — measure it once when "
                   "you load it"))
        self.c_dpi = self._chips(form, "PNG", "dpi", (
            (150, "150 dpi"), (300, "300 dpi")))
        self._chips(form, N_("Scale"), "scale", tuple(
            (n, f"1:{n}") for n in G.SCALES))
        self._chips(form, N_("Paper"), "paper", (("fit", N_("Fitted")),) + tuple(
            (k, k) for k in G.PAPERS_MM))
        self._check(f.box, N_("Legend with the level and the scale"),
                    "legend")
        lay.addWidget(f)

    def _picked(self, _it=None) -> None:
        self.chosen = {self.list.item(i).data(Qt.UserRole)
                       for i in range(self.list.count())
                       if self.list.item(i).checkState() == Qt.Checked}
        self._soon.start()

    def _set(self, key, value) -> None:
        if key == "ink" and value == "custom":
            c = QColorDialog.getColor(QColor(self.opts.get("custom",
                                                           "#111111")),
                                      self, tr("Ink"))
            if c.isValid():
                self.opts["custom"] = c.name()
        self.opts[key] = value
        if key == "levels":
            self.list.setVisible(value == "chosen")
        save_choices(self.opts)
        self._soon.start()

    # -- what is drawn ----------------------------------------------------------
    def level_ids(self) -> list:
        ids = [lv["id"] for lv in self.levels]
        mode = self.opts.get("levels", "this")
        if mode == "all":
            return ids
        if mode == "chosen":
            return [i for i in ids if i in self.chosen]
        return [self.here] if self.here in ids else ids[:1]

    def drawings(self) -> list:
        """Each level's drawing, kept while the choices that make it stay
        (the look only repaints)."""
        keys = ("what", "columns", "stairs", "rooms", "dims")
        sig = tuple(self.opts.get(k) for k in keys)
        out = []
        for lid in self.level_ids():
            got = self._cache.get((lid, sig))
            if got is None:
                got = G.drawing(self.doc, lid, self.opts)
                self._cache[(lid, sig)] = got
            out.append(got)
        return out

    def project(self) -> str:
        return ((self.doc.get("project") or {}).get("name") or "").strip()

    def redraw(self) -> None:
        drws = self.drawings()
        self.c_dpi.setEnabled(self.opts.get("format") == "png")
        img = QPixmap(*PREVIEW)
        img.fill(QColor("#2a2d32"))
        if not drws:
            self.pic.setPixmap(img)
            self.note.setText(tr("Pick at least one level."))
            self.warn.setText("")
            return
        pg = G.page(drws, self.opts)
        first = next((d for d in drws if d.get("id") == self.here), drws[0])
        pad = 14
        s = min((PREVIEW[0] - 2 * pad) / pg["w"],
                (PREVIEW[1] - 2 * pad) / pg["h"])
        ox = (PREVIEW[0] - pg["w"] * s) / 2
        oy = (PREVIEW[1] - pg["h"] * s) / 2
        p = QPainter(img)
        try:
            p.translate(ox, oy)
            if self.opts.get("back") == "clear":
                _checker(p, pg["w"] * s, pg["h"] * s)
            paint(p, first, pg, self.opts, s, self.project())
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(0, 0, pg["w"] * s, pg["h"] * s))
        finally:
            p.end()
        self.pic.setPixmap(img)
        many = len(drws)
        paper = tr("fitted to the drawing") if pg["paper"] == "fit" \
            else pg["paper"]
        self.note.setText(tr(
            "{n} page(s) · {w} × {h} mm ({paper}) · 1:{s} — showing «{lv}»",
            n=many, w=int(round(pg["w"])), h=int(round(pg["h"])),
            paper=paper, s=pg["scale"], lv=first.get("name", "")))
        warn = []
        if not pg["fits"]:
            warn.append(tr("The drawing does not fit {paper} at 1:{s} — a "
                           "smaller scale, a bigger paper or «Fitted»",
                           paper=pg["paper"], s=pg["scale"]))
        empty = [d["name"] for d in drws if not d["walls"]]
        if empty:
            warn.append(tr("No walls on: {names}", names=", ".join(empty)))
        if self.opts.get("walls") == "solid" and \
                self.opts.get("what") == "limits":
            warn.append(tr("Solid walls: the openings' limits do not show "
                           "on them"))
        if G.unseen(self.opts):
            warn.append(tr("A light ink on a light page is not seen — and "
                           "it comes back into References on white: a black "
                           "background or a darker ink"))
        self.warn.setText("\n".join(warn))

    # -- export -----------------------------------------------------------------
    def export(self) -> None:
        drws = [d for d in self.drawings() if d["walls"]]
        if not drws:
            self.warn.setText(tr("Nothing to export: the levels picked "
                                 "have no walls"))
            return
        pg = G.page(drws, self.opts)
        base = compat.document_path(self.ui.window)
        start = os.path.dirname(str(base)) if base else os.path.expanduser("~")
        proj = self.project()
        fmt = self.opts.get("format", "pdf")
        try:
            if fmt == "pdf":
                stem = G.file_stem(proj, drws[0]["name"] if len(drws) == 1
                                   else tr("levels"))
                path, _f = QFileDialog.getSaveFileName(
                    self, tr("Export the reference — PDF"),
                    os.path.join(start, stem + ".pdf"), "PDF (*.pdf)")
                if not path:
                    return
                render_pdf(path, drws, pg, self.opts, proj)
                msg = tr("Reference written: {f}", f=os.path.basename(path))
            else:
                if len(drws) == 1:
                    path, _f = QFileDialog.getSaveFileName(
                        self, tr("Export the reference — PNG"),
                        os.path.join(start, G.file_stem(
                            proj, drws[0]["name"]) + ".png"), "PNG (*.png)")
                    if not path:
                        return
                    targets = [(path, drws[0])]
                else:
                    folder = QFileDialog.getExistingDirectory(
                        self, tr("Export the references — a folder"), start)
                    if not folder:
                        return
                    targets = [(os.path.join(folder, G.file_stem(
                        proj, d["name"]) + ".png"), d) for d in drws]
                dpi = 0
                for path, d in targets:
                    dpi = render_png(path, d, pg, self.opts, proj)
                msg = tr("{n} reference image(s) written ({dpi} dpi)",
                         n=len(targets), dpi=dpi)
        except Exception as e:  # noqa: BLE001 — said, the window stays
            compat.log_error("reference generator export")
            self.warn.setText(tr("Could not export: {e}", e=str(e)))
            return
        save_choices(self.opts)
        compat.flash(self.ui.viewport, msg + " — " + tr(
            "load it on a level with «Image or PDF on this level…»"), 8000)
        self.accept()


def _checker(p: QPainter, w: float, h: float) -> None:
    """A clear background, seen as a checkerboard."""
    a, b = QColor("#d8dadd"), QColor("#f4f5f6")
    step = 8
    for j in range(int(h // step) + 1):
        for i in range(int(w // step) + 1):
            p.fillRect(QRectF(i * step, j * step, min(step, w - i * step),
                              min(step, h - j * step)),
                       a if (i + j) % 2 else b)


def open_window(ui, level_id: str | None = None) -> None:
    dlg = ReferenceGenerator(ui, level_id)
    dlg.exec()
