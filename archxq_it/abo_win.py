# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The OBJECTS window — Tools ▸ Objects (PLANO_OBJETOS_ABO.md §7, his design
approved 02/12/2026): 7 791 pieces of furniture and interiors of the Amazon
Berkeley Objects, CC BY 4.0.

A window of its own, floating and NOT modal (support #118: a library that
closes after each piece and does not let the view move is in the way): it
moves, it is resized, it remembers where it was. Search + ★ favourites,
Amazon's category, order, items per page, picture size, pages; the colour picture's
quality chosen before the download. Every download shows its bar.

A click on a card: the model comes (once), is made light (abo_glb), read by
IngeTrazo's own glTF importer and handed to IngeTrazo's own placement tool —
it follows the mouse, sits on the floor or a slab, a click drops it (one
Ctrl+Z), Esc gives it up. The window stays open for the next one.
"""
from __future__ import annotations

import concurrent.futures
import os
import queue
import threading

from PySide6.QtCore import QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import abo as AB
from .i18n import N_, current, tr
from .style import BLUE

KEY = "archxq/objects/"
THUMB = {"S": 96, "M": 140, "L": 200}     # the pictures are 256 px at most
#: rooms, families and their types (abo_categories.py, made by
#: make_abo_catalog.py — his call 03/12/2026), here only to be translated
FILTER_LABELS = (
    N_("Living room"), N_("Bedroom"), N_("Kitchen & dining"),
    N_("Home office"), N_("Bathroom"), N_("Kids' room"), N_("Entryway"),
    N_("Bar & game room"), N_("Outdoor"), N_("Any room"), N_("Sofas"),
    N_("Chairs"), N_("Stools & benches"), N_("Tables"), N_("Desks"),
    N_("Beds"), N_("Storage"), N_("Lighting"), N_("Rugs"), N_("Wall decor"),
    N_("Decor"), N_("Plants"), N_("Appliances"), N_("Fitness"),
    N_("Sectionals"), N_("Sleeper sofas & futons"), N_("Loveseats"),
    N_("Chaises"), N_("Office chairs"), N_("Dining chairs"), N_("Recliners"),
    N_("Rocking chairs & gliders"), N_("Bean bags"), N_("Kids' chairs"),
    N_("Folding chairs"), N_("Armchairs & accent chairs"),
    N_("Bar & counter stools"), N_("Ottomans & poufs"), N_("Benches"),
    N_("Stools"), N_("Nightstands"), N_("Coffee tables"),
    N_("Dining tables"), N_("Console tables"), N_("TV stands"),
    N_("Side & end tables"), N_("Other tables"), N_("Boards"),
    N_("Headboards"), N_("Mattresses"), N_("Daybeds"), N_("Beds & frames"),
    N_("Dressers & chests"), N_("TV & media units"),
    N_("Sideboards & buffets"), N_("Kitchen islands & carts"),
    N_("Bookcases & shelves"), N_("Wardrobes"), N_("Clothes racks"),
    N_("Boxes & baskets"), N_("Ladders"), N_("Cabinets"),
    N_("Outdoor lights"), N_("Floor lamps"), N_("Table lamps"),
    N_("Pendants & chandeliers"), N_("Wall lights & sconces"),
    N_("Ceiling lights"), N_("Lamps"), N_("Runners"), N_("Round rugs"),
    N_("Doormats & mats"), N_("Area rugs"), N_("Mirrors"), N_("Clocks"),
    N_("Picture frames"), N_("Wall art"), N_("Pillows & cushions"),
    N_("Vases"), N_("Slipcovers"), N_("Curtains"), N_("Candle holders"),
    N_("Other decor"), N_("Wall planters"), N_("Hanging planters"),
    N_("Planters"), N_("Fans"), N_("Air conditioners & heaters"),
    N_("TV mounts & stands"), N_("Canopies & gazebos"), N_("Other outdoor"),
    N_("Yoga mats"), N_("Weights & machines"))
#: the BIM class each family's piece carries (IFC 4)
IFC_CLASS = {7: "IfcLightFixture", 12: "IfcElectricAppliance"}
_POOL = concurrent.futures.ThreadPoolExecutor(
    max_workers=4, thread_name_prefix="axq-abothumb")

CSS = f"""
QWidget#axq_objects {{ background: rgb(36, 39, 44); }}
QLabel {{ color: #d6d9dd; background: transparent; }}
QLabel[axq="title"] {{ color: #f3f4f6; font-weight: bold; font-size: 15px; }}
QLabel[axq="muted"] {{ color: #9aa5b1; }}
QLabel[axq="heavy"] {{ color: #ffc27a; }}
QLabel[axq="cardname"] {{ color: #e6e8eb; }}
QLineEdit, QComboBox {{ color: #e6e8eb; background: rgb(28, 30, 34);
    border: 1px solid rgba(255,255,255,40); border-radius: 4px; padding: 3px 6px; }}
QLineEdit:focus {{ border-color: {BLUE}; }}
QComboBox QAbstractItemView {{ color: #e6e8eb; background: rgb(28, 30, 34);
    border: 1px solid rgba(255,255,255,40); outline: none;
    selection-color: white; selection-background-color: {BLUE}; }}
QComboBox QAbstractItemView::item {{ min-height: 22px; padding: 0 6px; }}
QComboBox QAbstractItemView::item:hover {{ color: white; background: {BLUE}; }}
QPushButton[axq="chip"] {{ color: #d6d9dd; background: rgba(255,255,255,18);
    border: none; border-radius: 4px; padding: 4px 10px; }}
QPushButton[axq="chip"]:hover {{ background: rgba(255,255,255,40); }}
QPushButton[axq="chip"]:checked {{ background: {BLUE}; color: white; }}
QPushButton[axq="chip"]:disabled {{ color: #5f6773; }}
QPushButton[axq="go"] {{ color: white; background: {BLUE}; border: none;
    border-radius: 4px; padding: 5px 12px; font-weight: bold; }}
QFrame[axq="card"] {{ background: rgba(255,255,255,10); border-radius: 6px; }}
QFrame[axq="card"]:hover {{ background: rgba(255,255,255,24); }}
QToolButton[axq="pic"] {{ background: white; border: 2px solid transparent;
    border-radius: 4px; }}
QToolButton[axq="pic"]:hover {{ border-color: {BLUE}; }}
QToolButton[axq="pic"] {{ color: #7b8794; font-size: 11px; }}
QToolButton[axq="pic"][state="failed"] {{ color: #c0621a; background: #fdf3ea; }}
QToolButton[axq="pic"][state="none"] {{ color: #9aa5b1; background: #f1f3f5; }}
QToolButton[axq="star"] {{ color: #8a929c; background: transparent; border: none;
    font-size: 15px; padding: 0 2px; }}
QToolButton[axq="star"]:checked {{ color: #ffd24d; }}
QFrame[axq="banner"] {{ background: rgba(47,111,179,60); border-radius: 6px; }}
QFrame[axq="strip"] {{ background: rgb(28, 30, 34); border-top: 1px solid rgba(255,255,255,30); }}
QProgressBar {{ background: rgba(255,255,255,20); border: none; border-radius: 3px;
    height: 8px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {BLUE}; border-radius: 3px; }}
QScrollArea {{ background: transparent; border: none; }}
QWidget#axq_objgrid {{ background: transparent; }}
"""


def _dims(it, unit: bool = True) -> str:
    """W × D × H as the document shows lengths (metres, feet-inches…)."""
    from . import compat
    w, d, h = it[AB.F_W], it[AB.F_D], it[AB.F_H]
    try:
        if compat.doc_length_unit() != "m":
            return " × ".join(compat.fmt_num(v) for v in (w, d, h))
    except Exception:  # noqa: BLE001 — no document: metres
        pass
    return f"{w:.2f} × {d:.2f} × {h:.2f}" + (" m" if unit else "")


def _two_lines(text: str, fm, width: int) -> str:
    """``text`` in two lines of ``width`` px at most — the second ends in
    «…» when it does not fit (a 3-line name was cut top and bottom)."""
    lines, cur = [], ""
    for word in text.split():
        test = f"{cur} {word}".strip()
        if fm.horizontalAdvance(test) <= width or not cur:
            cur = test
            continue
        lines.append(cur)
        cur = word
    lines.append(cur)
    if len(lines) <= 2 and all(fm.horizontalAdvance(x) <= width
                               for x in lines):
        return "\n".join(lines)
    first = lines[0] if fm.horizontalAdvance(lines[0]) <= width else \
        fm.elidedText(lines[0], Qt.ElideRight, width)
    rest = " ".join(lines[1:])
    return first + "\n" + fm.elidedText(rest, Qt.ElideRight, width)


def _mb(n_bytes: float) -> str:
    return f"{n_bytes / 1e6:.1f} MB"


def _set(key: str, value) -> None:
    QSettings().setValue(KEY + key, value)


def _get(key: str, default, kind=str):
    raw = QSettings().value(KEY + key, default)
    try:
        return kind(raw)
    except (TypeError, ValueError):
        return default


def load_folder() -> None:
    """His folder for the objects, as he chose it (read at start too)."""
    AB.set_root(_get("folder", "") or None)


class _Row(QFrame):
    """One line of the progress strip: what is happening, its bar, Stop."""

    def __init__(self, on_stop) -> None:
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.text = QLabel("")
        self.text.setMinimumWidth(220)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFixedHeight(8)
        self.stop = QPushButton(tr("Stop"))
        self.stop.setProperty("axq", "chip")
        self.stop.clicked.connect(on_stop)
        lay.addWidget(self.text, 2)
        lay.addWidget(self.bar, 3)
        lay.addWidget(self.stop)
        self.hide()

    def show_at(self, text: str, frac: float | None) -> None:
        self.text.setText(text)
        if frac is None:
            self.bar.setRange(0, 0)           # busy: no measure
        else:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(max(0.0, min(1.0, frac)) * 1000))
        self.show()


class ObjectsWindow(QWidget):
    _one: "ObjectsWindow | None" = None

    def __init__(self, ui) -> None:
        super().__init__(ui.window, Qt.Tool)
        self.ui = ui
        self.setObjectName("axq_objects")
        self.setWindowTitle(tr("Objects — ArchXQ IT"))
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setStyleSheet(CSS)
        self.setMinimumSize(420, 420)
        load_folder()
        self.lang = current()
        self.favs = AB.favourites()
        self.found: list = []
        self.number = 1
        self.cards: dict = {}                # id -> (frame, picture button)
        self._gen = 0                        # the page on screen (pictures)
        self._q: queue.Queue = queue.Queue()
        self._stop_bulk = False
        self._stop_model = False
        self._bulk = None
        self._job = None                     # the model on its way: its item
        self._tick = QTimer(self)
        self._tick.setInterval(100)
        self._tick.timeout.connect(self._drain)
        self._tick.start()
        self._typing = QTimer(self)
        self._typing.setSingleShot(True)
        self._typing.setInterval(250)
        self._typing.timeout.connect(lambda: self.refresh(first=True))
        self._build()
        geo = QSettings().value(KEY + "geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        else:
            self.resize(760, 820)
        self.refresh(first=True)

    # ---- the layout ----------------------------------------------------------------
    def _build(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 0)
        lay.setSpacing(7)
        head = QHBoxLayout()
        t = QLabel(tr("Objects"))
        t.setProperty("axq", "title")
        head.addWidget(t)
        n = len(AB.items())
        sub = QLabel(tr("{n} pieces of furniture and interiors, at real size",
                        n=f"{n:,}".replace(",", " ")))
        sub.setProperty("axq", "muted")
        head.addWidget(sub)
        head.addStretch(1)
        guide_btn = QPushButton("?  " + tr("Guide"))
        guide_btn.setProperty("axq", "chip")
        guide_btn.setToolTip(tr("How to find, choose and place an object"))
        guide_btn.clicked.connect(self._guide)
        head.addWidget(guide_btn)
        self.folder_btn = QPushButton(tr("Folder…"))
        self.folder_btn.setProperty("axq", "chip")
        self.folder_btn.clicked.connect(self._folder_menu)
        head.addWidget(self.folder_btn)
        lay.addLayout(head)

        # 1 — search + favourites
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(
            tr("Search: name, code, line or colour (sofa grey, B07…)"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self._typing.start())
        row.addWidget(self.search, 1)
        self.fav_only = QPushButton("★ " + tr("Favourites"))
        self.fav_only.setProperty("axq", "chip")
        self.fav_only.setCheckable(True)
        self.fav_only.toggled.connect(lambda _on: self.refresh(first=True))
        row.addWidget(self.fav_only)
        lay.addLayout(row)

        # 2 — where it goes · what it is · its type (his call 03/12/2026:
        # «the two filters you suggested»; Amazon's own store categories
        # are kept for the search: «furniture», «home décor»…)
        row = QHBoxLayout()
        self.room = QComboBox()
        self.room.setMaxVisibleItems(20)
        self.family = QComboBox()
        self.family.setMaxVisibleItems(20)
        self.kind = QComboBox()
        self.kind.setMaxVisibleItems(20)
        self.room.addItem("", -1)
        for i, _label in enumerate(AB.rooms()):
            self.room.addItem("", i)
        self.family.addItem("", -1)
        for i, _label in sorted(enumerate(AB.families()),
                                key=lambda x: AB._fold(tr(x[1]))):
            self.family.addItem("", i)
        for combo, key in ((self.room, "room"), (self.family, "family")):
            k = combo.findData(_get(key, -1, int))
            combo.setCurrentIndex(max(k, 0))
        self._fill_kinds(_get("type", -1, int))
        self.room.currentIndexChanged.connect(
            lambda _i: self.refresh(first=True))
        self.family.currentIndexChanged.connect(self._family_changed)
        self.kind.currentIndexChanged.connect(
            lambda _i: self.refresh(first=True))
        row.addWidget(self.room, 1)
        row.addWidget(self.family, 1)
        row.addWidget(self.kind, 1)
        lay.addLayout(row)
        opts = QHBoxLayout()               # (they go at the texture's row)
        row = opts
        self.sort = QComboBox()
        for key, label in (("name", tr("By name")), ("size", tr("Biggest first")),
                           ("weight", tr("Lightest download first"))):
            self.sort.addItem(label, key)
        k = self.sort.findData(_get("sort", "name"))
        self.sort.setCurrentIndex(max(k, 0))
        self.sort.currentIndexChanged.connect(lambda _i: self.refresh(first=True))
        row.addWidget(self.sort, 1)
        row.addWidget(QLabel(tr("Per page")))
        self.per = QComboBox()
        for n in AB.PER_PAGE:
            self.per.addItem(str(n), n)
        k = self.per.findData(_get("per_page", 24, int))
        self.per.setCurrentIndex(k if k >= 0 else 1)
        self.per.currentIndexChanged.connect(lambda _i: self.refresh(first=True))
        row.addWidget(self.per)
        row.addWidget(QLabel(tr("Pictures")))
        self.size_group = QButtonGroup(self)
        size_now = _get("thumb", "M")
        for key in ("S", "M", "L"):
            b = QPushButton(key)
            b.setProperty("axq", "chip")
            b.setCheckable(True)
            b.setChecked(key == size_now)
            b.setToolTip({"S": tr("Small"), "M": tr("Medium"),
                          "L": tr("Large")}[key])
            self.size_group.addButton(b)
            b.clicked.connect(lambda _c=False, k=key: self._thumb_size(k))
            row.addWidget(b)

        # 3 — the texture's quality (before the download)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Texture")))
        self.q_group = QButtonGroup(self)
        q_now = _get("quality", AB.DEFAULT_QUALITY)
        tips = {"1k": tr("1K — light: many copies, the back of the scene"),
                "2k": tr("2K — sharp up close, a quarter of the 4K's weight "
                         "(recommended)"),
                "4k": tr("4K — as the model came: close-ups and renders")}
        for q in AB.QUALITIES:
            b = QPushButton(q.upper())
            b.setProperty("axq", "chip")
            b.setCheckable(True)
            b.setChecked(q == q_now)
            b.setToolTip(tips[q])
            self.q_group.addButton(b)
            b.clicked.connect(lambda _c=False, k=q: (_set("quality", k),
                                                     self._quality_note()))
            row.addWidget(b)
        self.q_note = QLabel("")
        self.q_note.setProperty("axq", "muted")
        row.addWidget(self.q_note, 1)
        row.addLayout(opts)
        lay.addLayout(row)
        self._quality_note()

        # the first time: all the pictures at once (his ask)
        self.banner = QFrame()
        self.banner.setProperty("axq", "banner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(10, 8, 10, 8)
        self.banner_text = QLabel("")
        self.banner_text.setWordWrap(True)
        bl.addWidget(self.banner_text, 1)
        self.banner_go = QPushButton(tr("Download the pictures"))
        self.banner_go.setProperty("axq", "go")
        self.banner_go.clicked.connect(self.start_bulk)
        bl.addWidget(self.banner_go)
        lay.addWidget(self.banner)

        # 4 — the pages
        row = QHBoxLayout()
        self.found_lbl = QLabel("")
        self.found_lbl.setProperty("axq", "muted")
        row.addWidget(self.found_lbl, 1)
        self.b_first, self.b_prev = QPushButton("|◀"), QPushButton("◀")
        self.b_next, self.b_last = QPushButton("▶"), QPushButton("▶|")
        self.page_lbl = QLabel("")
        for b, go in ((self.b_first, lambda: self.go(1)),
                      (self.b_prev, lambda: self.go(self.number - 1)),
                      (self.b_next, lambda: self.go(self.number + 1)),
                      (self.b_last, lambda: self.go(10 ** 9))):
            b.setProperty("axq", "chip")
            b.clicked.connect(go)
        row.addWidget(self.b_first)
        row.addWidget(self.b_prev)
        row.addWidget(self.page_lbl)
        row.addWidget(self.b_next)
        row.addWidget(self.b_last)
        lay.addLayout(row)

        # 5 — the cards
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_w = QWidget()
        self.grid_w.setObjectName("axq_objgrid")
        self.grid = QGridLayout(self.grid_w)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.scroll.setWidget(self.grid_w)
        lay.addWidget(self.scroll, 1)
        self.empty = QLabel("")
        self.empty.setProperty("axq", "muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        self.empty.hide()
        lay.addWidget(self.empty)

        # the strip: every download, its bar (his ask, 02/12)
        strip = QFrame()
        strip.setProperty("axq", "strip")
        sl = QVBoxLayout(strip)
        sl.setContentsMargins(0, 6, 0, 4)
        sl.setSpacing(4)
        self.row_pics = _Row(self.stop_bulk)
        self.row_model = _Row(self.stop_model)
        sl.addWidget(self.row_pics)
        sl.addWidget(self.row_model)
        foot = QHBoxLayout()
        self.credit = QLabel(AB.credit())
        self.credit.setProperty("axq", "muted")
        foot.addWidget(self.credit, 1)
        self.space = QLabel("")
        self.space.setProperty("axq", "muted")
        foot.addWidget(self.space)
        sl.addLayout(foot)
        lay.addWidget(strip)
        self._banner()
        self._space()

    def _guide(self) -> None:
        from . import guide
        guide.open_guide("objects", self)

    # ---- settings -------------------------------------------------------------------
    def quality(self) -> str:
        return _get("quality", AB.DEFAULT_QUALITY)

    def _quality_note(self) -> None:
        self.q_note.setText(tr("the colour picture that goes into your project"))

    def _thumb_size(self, key: str) -> None:
        _set("thumb", key)
        self.refresh()

    def _px(self) -> int:
        return THUMB.get(_get("thumb", "M"), THUMB["M"])

    # ---- the list -------------------------------------------------------------------
    def refresh(self, first: bool = False) -> None:
        room, fam, kind = (self._val(self.room), self._val(self.family),
                           self._val(self.kind))
        _set("room", -1 if room is None else room)
        _set("family", -1 if fam is None else fam)
        _set("type", -1 if kind is None else kind)
        _set("sort", self.sort.currentData())
        _set("per_page", self.per.currentData())
        self.found = AB.query(self.search.text(), fam,
                              self.favs if self.fav_only.isChecked() else None,
                              self.sort.currentData() or "name", self.lang,
                              None, room, kind)
        self._recount(room, fam, kind)
        if first:
            self.number = 1
        self.go(self.number)

    @staticmethod
    def _val(combo):
        v = combo.currentData()
        return None if v is None or v < 0 else v

    def _family_changed(self, _i=None) -> None:
        self._fill_kinds(-1)
        self.refresh(first=True)

    def _fill_kinds(self, keep: int) -> None:
        """The family's types (Sofas → Sectionals, Loveseats…); only with a
        family picked."""
        fam = self._val(self.family)
        self.kind.blockSignals(True)
        self.kind.clear()
        self.kind.addItem("", -1)
        if fam is not None:
            for i, _label in enumerate(AB.types(fam)):
                self.kind.addItem("", i)
        k = self.kind.findData(keep)
        self.kind.setCurrentIndex(max(k, 0))
        self.kind.setEnabled(fam is not None)
        self.kind.setToolTip("" if fam is not None else
                             tr("Pick a family first: its types come here"))
        self.kind.blockSignals(False)

    def _recount(self, room, fam, kind) -> None:
        """Each list says how many each choice would show, with the
        other two as they are."""
        favs = self.favs if self.fav_only.isChecked() else None
        base = AB.query(self.search.text(), None, favs, "none", self.lang)
        nr = [0] * len(AB.rooms())
        nf = [0] * len(AB.families())
        nk = [0] * len(AB.types(fam)) if fam is not None else []
        rooms_all = fams_all = kinds_all = 0
        for it in base:
            r_ok = room is None or it[AB.F_ROOM] == room
            f_ok = fam is None or it[AB.F_FAM] == fam
            k_ok = kind is None or it[AB.F_TYPE] == kind
            if f_ok and k_ok:
                nr[it[AB.F_ROOM]] += 1
                rooms_all += 1
            if r_ok:
                nf[it[AB.F_FAM]] += 1
                fams_all += 1
                if f_ok and fam is not None:
                    nk[it[AB.F_TYPE]] += 1
                    kinds_all += 1
        for combo, labels, counts, every, word in (
                (self.room, AB.rooms(), nr, rooms_all, tr("All rooms")),
                (self.family, AB.families(), nf, fams_all,
                 tr("All families")),
                (self.kind, AB.types(fam) if fam is not None else [], nk,
                 kinds_all, tr("All types"))):
            combo.blockSignals(True)
            for row in range(combo.count()):
                d = combo.itemData(row)
                if d is None or d < 0:
                    combo.setItemText(row, f"{word} ({every})"
                                      if combo is not self.kind or
                                      fam is not None else word)
                elif d < len(labels):
                    combo.setItemText(row, f"{tr(labels[d])} ({counts[d]})")
            combo.blockSignals(False)

    def go(self, number: int) -> None:
        per = self.per.currentData() or 24
        total = AB.pages(len(self.found), per)
        self.number = min(max(number, 1), total)
        n = len(self.found)
        self.found_lbl.setText(tr("{n} found", n=n) if n != 1
                               else tr("1 found"))
        self.page_lbl.setText(tr("Page {a} / {b}", a=self.number, b=total))
        self.b_first.setEnabled(self.number > 1)
        self.b_prev.setEnabled(self.number > 1)
        self.b_next.setEnabled(self.number < total)
        self.b_last.setEnabled(self.number < total)
        self._fill(AB.page(self.found, self.number, per))

    def _fill(self, shown: list) -> None:
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.cards = {}
        if not shown:
            self.empty.setText(
                tr("No favourite yet: the ☆ under a picture keeps it here.")
                if self.fav_only.isChecked() and not self.favs
                else tr("Nothing found. Fewer words, another room or family, "
                        "or «All rooms»."))
            self.empty.show()
            self.scroll.hide()
            return
        self.empty.hide()
        self.scroll.show()
        for it in shown:
            self.cards[it[AB.F_ID]] = self._card(it)
        self._lay_out()
        self.scroll.verticalScrollBar().setValue(0)
        # a new page: the pictures still waiting for the pages before are
        # given up — the page on screen always comes first (his page 40
        # took ~40 s behind the 39 he had passed, 02/12)
        self._gen += 1
        for it in shown:
            if AB.has_thumb(it):
                self._picture(it[AB.F_ID], AB.thumb_path(it))
            elif it[AB.F_IMAGE]:
                _POOL.submit(self._thumb_job, it, self._gen)
            else:
                self._pic_note(it[AB.F_ID], "none")

    def _lay_out(self, force: bool = True) -> None:
        px = self._px()
        bar = self.scroll.verticalScrollBar().sizeHint().width()
        room = self.scroll.width() - 2 - bar
        cols = max(1, (room + 8) // (px + 14 + 8))
        if not force and cols == getattr(self, "_cols", 0):
            return
        self._cols = cols
        frames = [f for f, _p in self.cards.values()]
        for w in frames:
            self.grid.removeWidget(w)
        for i, w in enumerate(frames):
            self.grid.addWidget(w, i // cols, i % cols)

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        if self.cards:
            self._lay_out(force=False)

    def showEvent(self, e) -> None:  # noqa: N802
        super().showEvent(e)
        # (the columns: from the width it really has, once on screen)
        QTimer.singleShot(0, lambda: self.cards and self._lay_out())

    def _card(self, it):
        px = self._px()
        f = QFrame()
        f.setProperty("axq", "card")
        f.setFixedWidth(px + 14)
        v = QVBoxLayout(f)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(3)
        pic = QToolButton()
        pic.setProperty("axq", "pic")
        pic.setFixedSize(px + 2, px + 2)
        pic.setIconSize(QSize(px - 4, px - 4))
        pic.setCursor(Qt.PointingHandCursor)
        # until its picture is here, the card SAYS so (his note, 02/12: a
        # white square under a right name looked like a failure)
        pic.setText("⋯\n" + tr("Loading the picture"))
        name = AB.name_of(it, self.lang)
        mb = float(it[AB.F_MB] or 0)
        tip = [f"<b>{name}</b>"]
        if it[AB.F_BRAND]:
            tip.append(it[AB.F_BRAND])
        if it[AB.F_COLOUR]:
            tip.append(tr("Colour: {c}", c=it[AB.F_COLOUR]))
        tip.append(_dims(it))
        tip.append(tr("{faces} faces · download {mb}", faces=it[AB.F_FACES],
                      mb=f"{mb:.1f} MB"))
        tip.append(tr("Code: {code}", code=it[AB.F_ID]))
        tip.append("<i>" + tr("Click: place it in the model") + "</i>")
        pic.setToolTip("<br>".join(tip))
        pic.clicked.connect(lambda _c=False, i=it: self.place(i))
        v.addWidget(pic)
        lab = QLabel("")
        lab.setProperty("axq", "cardname")
        lab.setWordWrap(True)
        lab.setFixedHeight(lab.fontMetrics().lineSpacing() * 2 + 2)
        lab.setText(_two_lines(name, lab.fontMetrics(), px))
        lab.setToolTip(name)
        v.addWidget(lab)
        dims = QLabel(_dims(it, unit=False).replace(" × ", "×"))
        dims.setToolTip(_dims(it))
        dims.setProperty("axq", "muted")
        v.addWidget(dims)
        row = QHBoxLayout()
        row.setSpacing(4)
        w = QLabel(f"{mb:.0f} MB" if mb >= 1 else f"{mb:.1f} MB")
        w.setProperty("axq", "heavy" if AB.heavy(it) else "muted")
        if AB.heavy(it):
            w.setToolTip(tr("A heavy download — its texture is made light "
                            "before it goes into the project"))
        row.addWidget(w)
        row.addStretch(1)
        star = QToolButton()
        star.setProperty("axq", "star")
        star.setCheckable(True)
        star.setChecked(it[AB.F_ID] in self.favs)
        star.setText("★" if star.isChecked() else "☆")
        star.setToolTip(tr("Favourite"))
        star.toggled.connect(lambda on, i=it, s=star: self._star(i, s, on))
        row.addWidget(star)
        v.addLayout(row)
        return f, pic

    def _star(self, it, star, on: bool) -> None:
        star.setText("★" if on else "☆")
        self.favs = AB.set_favourite(it[AB.F_ID], on)
        if self.fav_only.isChecked() and not on:
            QTimer.singleShot(0, self.refresh)

    # ---- pictures -------------------------------------------------------------------
    def _thumb_job(self, it, gen: int) -> None:
        if gen != self._gen:
            return                           # its page is gone: given up
        try:
            path = AB.fetch_thumb(it)
        except Exception:  # noqa: BLE001 — offline: the card says so
            path = None
        self._q.put(("thumb", it[AB.F_ID], path))

    def _pic_note(self, oid: str, state: str) -> None:
        """The card without its picture says why: «none» (the object has
        none), «failed» (it could not come)."""
        got = self.cards.get(oid)
        if got is None:
            return
        text = tr("No picture") if state == "none" else \
            tr("Picture not loaded\n(no internet?)")
        try:
            got[1].setText(text)
            got[1].setProperty("state", state)
            got[1].style().unpolish(got[1])
            got[1].style().polish(got[1])
        except RuntimeError:                 # the card went (another page)
            pass

    def _picture(self, oid: str, path: str) -> None:
        got = self.cards.get(oid)
        if got is None:
            return
        pm = QPixmap(path)
        if pm.isNull():
            self._pic_note(oid, "failed")
            return
        px = self._px() - 4
        try:
            got[1].setText("")
            got[1].setIcon(pm.scaled(px, px, Qt.KeepAspectRatio,
                                     Qt.SmoothTransformation))
        except RuntimeError:                 # the card went (another page)
            pass

    def _banner(self) -> None:
        missing = len(AB.thumbs_missing())
        if missing == 0 or self._bulk is not None:
            self.banner.hide()
            return
        whole = sum(1 for it in AB.items() if it[AB.F_IMAGE])
        mb = max(1, round(64 * missing / max(whole, 1)))
        if missing >= whole:
            text = tr("First time here: download the pictures of all {n} "
                      "objects at once (about {mb} MB). They stay in your "
                      "folder and every page opens at once. Or just browse: "
                      "each page brings its own.", n=f"{whole:,}".replace(",", " "),
                      mb=mb)
        else:
            text = tr("{n} pictures still to download (about {mb} MB).",
                      n=f"{missing:,}".replace(",", " "), mb=mb)
        self.banner_text.setText(text)
        self.banner.show()

    def start_bulk(self) -> None:
        if self._bulk is not None:
            return
        self._stop_bulk = False
        self.banner.hide()
        self.row_pics.show_at(tr("Pictures: starting…"), 0.0)

        def body():
            try:
                got, failed = AB.fetch_all_thumbs(
                    progress=lambda d, t: self._q.put(("bulk", d, t)),
                    stop=lambda: self._stop_bulk)
            except Exception as e:  # noqa: BLE001
                got, failed = 0, -1
                self._q.put(("bulk_err", str(e)))
            self._q.put(("bulk_end", got, failed))
        self._bulk = threading.Thread(target=body, daemon=True,
                                      name="axq-abobulk")
        self._bulk.start()

    def stop_bulk(self) -> None:
        self._stop_bulk = True
        self.row_pics.show_at(tr("Pictures: stopping…"), None)

    # ---- placing --------------------------------------------------------------------
    def place(self, it) -> None:
        if self._job is not None:
            self.row_model.show_at(
                tr("Wait — «{name}» is still on its way",
                   name=AB.name_of(self._job, self.lang)), None)
            return
        self._job = it
        self._stop_model = False
        q = self.quality()
        name = AB.name_of(it, self.lang)
        self.row_model.show_at(tr("«{name}»: starting…", name=name), 0.0)

        def body():
            try:
                if not AB.has_model(it):
                    AB.fetch_model(it, lambda g, t: self._q.put(
                        ("dl", g, t)), lambda: self._stop_model)
                ready = AB.ready_path(it, q)
                if not os.path.isfile(ready):
                    self._q.put(("stage", tr("«{name}»: making the texture {q}…",
                                             name=name, q=q.upper())))
                    from . import abo_glb
                    abo_glb.make_light(AB.model_path(it), ready,
                                       AB.QUALITY_PX[q],
                                       lambda: self._stop_model)
                self._q.put(("stage", tr("«{name}»: reading the model…",
                                         name=name)))
                from pathlib import Path

                from formats.glb import read_triangles
                batches, _js = read_triangles(Path(ready))
                self._q.put(("built", it, batches, q))
            except AB.Stopped:
                self._q.put(("stopped",))
            except Exception as e:  # noqa: BLE001 — said on the strip
                self._q.put(("fail", str(e)[:120]))
        threading.Thread(target=body, daemon=True, name="axq-abomodel").start()

    def stop_model(self) -> None:
        self._stop_model = True

    def _hand_over(self, it, batches, q: str) -> None:
        """On the main thread: the mesh is made and given to IngeTrazo's own
        placement tool (it follows the mouse; a click drops it)."""
        from core.group import Group
        from formats.glb import build_mesh

        from . import compat
        name = AB.name_of(it, self.lang)
        self.row_model.show_at(tr("«{name}»: building the model…", name=name),
                               None)
        QApplication.processEvents()
        mesh = build_mesh(batches)
        g = Group(mesh, name=name[:60])
        g.source = f"ABO {it[AB.F_ID]}"
        g.ifc = {"class": IFC_CLASS.get(it[AB.F_FAM], "IfcFurniture"),
                 "name": name[:60]}
        compat.tag(g, "object", abo=it[AB.F_ID], quality=q,
                   credit="Amazon.com · CC BY 4.0")
        try:
            self.ui._drop_tool()             # ArchXQ's own tool steps aside
        except Exception:  # noqa: BLE001
            pass
        self.ui.window._start_place(g)
        compat.flash(self.ui.viewport,
                     tr("«{name}» follows the mouse — click to place it, "
                        "Esc to give it up", name=name), 6000)
        self.row_model.hide()
        self._job = None
        self._space()
        try:
            self.ui.viewport.setFocus()
        except Exception:  # noqa: BLE001
            pass

    # ---- the worker's news ----------------------------------------------------------
    def _drain(self) -> None:
        last = {}
        while True:
            try:
                msg = self._q.get_nowait()
            except queue.Empty:
                break
            kind = msg[0]
            if kind in ("bulk", "dl"):
                last[kind] = msg                  # (only the newest counts)
                continue
            if kind == "thumb":
                if msg[2]:
                    self._picture(msg[1], msg[2])
                else:
                    self._pic_note(msg[1], "failed")
            elif kind == "bulk_end":
                self._bulk = None
                got, failed = msg[1], msg[2]
                if self._stop_bulk:
                    self.row_pics.show_at(tr("Pictures: stopped — the "
                                             "download goes on where it "
                                             "stopped"), 0.0)
                    QTimer.singleShot(4000, self.row_pics.hide)
                elif failed:
                    self.row_pics.show_at(
                        tr("Pictures: {n} could not come (no internet?) — "
                           "try again", n=failed), 1.0)
                    QTimer.singleShot(6000, self.row_pics.hide)
                else:
                    self.row_pics.show_at(tr("Pictures: all here"), 1.0)
                    QTimer.singleShot(2500, self.row_pics.hide)
                self._banner()
                self.refresh()
                self._space()
            elif kind == "stage":
                self.row_model.show_at(msg[1], None)
            elif kind == "built":
                try:
                    self._hand_over(msg[1], msg[2], msg[3])
                except Exception as e:  # noqa: BLE001
                    self._job = None
                    self.row_model.show_at(
                        tr("It could not be placed: {e}", e=str(e)[:100]), 0.0)
            elif kind == "stopped":
                self._job = None
                self.row_model.show_at(tr("Stopped — nothing was placed"), 0.0)
                QTimer.singleShot(3000, self.row_model.hide)
            elif kind == "fail":
                name = AB.name_of(self._job, self.lang) if self._job else ""
                self._job = None
                self.row_model.show_at(
                    tr("«{name}» could not come: {e} — try again",
                       name=name, e=msg[1]), 0.0)
        if "bulk" in last:
            _k, d, t = last["bulk"]
            self.row_pics.show_at(tr("Pictures: {d} / {t}", d=d, t=t),
                                  d / max(t, 1))
        if "dl" in last and self._job is not None:
            _k, g, t = last["dl"]
            self.row_model.show_at(
                tr("«{name}»: downloading {got} / {total}",
                   name=AB.name_of(self._job, self.lang), got=_mb(g),
                   total=_mb(t)), g / t if t else None)

    # ---- his folder -----------------------------------------------------------------
    def _space(self) -> None:
        u = AB.used()
        self.space.setText(tr("In your folder: {mb}", mb=_mb(sum(u.values()))))

    def _folder_menu(self) -> None:
        m = QMenu(self)
        a = m.addAction(AB.root())
        a.setEnabled(False)
        u = AB.used()
        a = m.addAction(tr("Pictures {p} · models {m}", p=_mb(u["thumbs"]),
                           m=_mb(u["models"] + u["ready"])))
        a.setEnabled(False)
        m.addSeparator()
        m.addAction(tr("Open the folder"), lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(AB.root())))
        m.addAction(tr("Choose another folder…"), self._choose_folder)
        if u["models"] + u["ready"]:
            m.addAction(tr("Remove the downloaded models ({mb})",
                           mb=_mb(u["models"] + u["ready"])),
                        self._clear_models)
        m.exec(self.folder_btn.mapToGlobal(self.folder_btn.rect().bottomLeft()))

    def _choose_folder(self) -> None:
        if self._bulk is not None or self._job is not None:
            QMessageBox.information(self, tr("Objects"),
                                    tr("Wait for the downloads to end (or "
                                       "stop them) before changing the "
                                       "folder."))
            return
        path = QFileDialog.getExistingDirectory(self, tr("The objects' folder"),
                                                AB.root())
        if not path:
            return
        path = os.path.join(path, "ArchXQ objects") if os.listdir(path) and \
            not os.path.isfile(os.path.join(path, "favourites.json")) and \
            not os.path.isdir(os.path.join(path, "thumbs")) else path
        u = AB.used()
        if sum(u.values()) and QMessageBox.question(
                self, tr("Objects"),
                tr("Move what was downloaded ({mb}) to the new folder?",
                   mb=_mb(sum(u.values())))) == QMessageBox.Yes:
            self.row_model.show_at(tr("Moving to the new folder…"), None)
            QApplication.processEvents()
            try:
                AB.move_to(path, lambda i, n: (
                    self.row_model.show_at(tr("Moving {i} / {n}", i=i, n=n),
                                           i / max(n, 1)),
                    QApplication.processEvents()))
            except OSError as e:
                QMessageBox.warning(self, tr("Objects"), str(e))
                self.row_model.hide()
                return
            self.row_model.hide()
        else:
            os.makedirs(path, exist_ok=True)
            AB.set_root(path)
        _set("folder", AB.root())
        self.favs = AB.favourites()
        self._banner()
        self._space()
        self.refresh()

    def _clear_models(self) -> None:
        u = AB.used()
        if QMessageBox.question(
                self, tr("Objects"),
                tr("Remove the downloaded models ({mb})? The pictures and "
                   "your favourites stay; the objects already in your "
                   "projects are not touched.",
                   mb=_mb(u["models"] + u["ready"]))) != QMessageBox.Yes:
            return
        AB.clear_models()
        self._space()

    # ---- closing --------------------------------------------------------------------
    def closeEvent(self, e) -> None:  # noqa: N802
        QSettings().setValue(KEY + "geometry", self.saveGeometry())
        self._stop_bulk = True
        self._stop_model = True
        ObjectsWindow._one = None
        super().closeEvent(e)


def open_window(ui) -> ObjectsWindow:
    """Tools ▸ Objects: the window (the one already open comes forward)."""
    w = ObjectsWindow._one
    if w is None:
        w = ObjectsWindow(ui)
        ObjectsWindow._one = w
    w.show()
    w.raise_()
    w.activateWindow()
    return w
