# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR wall / slab type in a window of its own (PLANO_NOVO_TIPO_CAMADAS.md,
his OK 2026-10-28): its name, its LAYERS — the same editor as a wall's
Layers tab — and its section drawn LARGE beside them (his: «at a real
wall's thickness the layers can't be seen; zoomed, they can»).

«+ New type» opens it empty (or with the selected wall's layers): the type
is born ready, no wall needed. A card's double-click / «Edit…» opens it with
the type: Save changes every element of it.

The rows are the wall window's own code (``dialogs.WallDialog``'s layer
methods, borrowed as they are — that window is not touched)."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QVBoxLayout,
                               QWidget)

from . import look as L
from .dialogs import ElementDialog, WallDialog
from .i18n import tr

class _Total:
    """The window's «thickness box» for the borrowed code: just the sum."""

    def __init__(self) -> None:
        self.v = 0.0

    def value(self) -> float:
        return self.v

    def setValue(self, v: float) -> None:  # noqa: N802 — a box's name
        self.v = float(v)


class TypeDialog(QDialog):
    """``kind`` "wall" | "slab"; ``ty`` the type to edit (None: a new one);
    ``layers`` to start a new one with; ``n`` its elements (editing).
    ``result()`` after ``exec()`` → {"name", "layers", "t", "frame"} (a
    wall's core: solid — None — or light-framed, framing.py)."""

    #: the rows, as a wall's Layers tab draws and changes them
    _build_rows = WallDialog._build_rows
    _add_layer = WallDialog._add_layer
    _move = WallDialog._move
    _remove = WallDialog._remove
    _layer_name = WallDialog._layer_name
    _layer_t = WallDialog._layer_t
    _layers_changed = WallDialog._layers_changed
    #: the eye (layerview.py): a type being edited — ui gives ``layer_eye``
    _eye_owner = WallDialog._eye_owner
    _eye_keys = WallDialog._eye_keys
    _eye_buttons = WallDialog._eye_buttons
    _eye_click = WallDialog._eye_click
    _eye_show_all = WallDialog._eye_show_all

    def __init__(self, kind: str, ty: dict | None, layers: list | None,
                 n: int = 0, from_sel: bool = False, frame=None,
                 parent=None, doc: dict | None = None,
                 look: dict | None = None) -> None:
        """``doc`` (a wall type): the project — its «Material» tab picks
        the TYPE's look (``look``: what it wears now; 25/11/2026)."""
        super().__init__(parent)
        self.kind = kind
        self.doc = doc
        self.ty_id = ty["id"] if ty is not None else None
        self.look = dict(look or {})
        self.picked: dict = {}           # part → ref: picked in «Material»
        self.mat = None                  # (its tab, made when shown)
        self._mat_sig = None
        self.LW = ElementDialog.LW if kind == "slab" else WallDialog.LW
        self.editing = ty is not None
        src = ty["layers"] if ty is not None else layers
        self.layers = copy.deepcopy(list(src or [])) or [
            {"id": "core", "name": "", "t": 0.15, "role": "core"}]
        for k, la in enumerate(self.layers):
            la.setdefault("id", f"l{k}")
        self._tot = _Total()
        self.setWindowTitle(
            (tr("Slab type «{n}»", n=ty["name"]) if kind == "slab"
             else tr("Wall type «{n}»", n=ty["name"])) if self.editing else
            tr("New slab type") if kind == "slab" else tr("New wall type"))
        # (its Material tab: as wide as a wall's — the gallery's sources
        # cut at 660)
        self.setMinimumWidth(840 if kind == "wall" and doc is not None
                             else 660)
        L.dress(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(8)
        head = QHBoxLayout()
        lab = QLabel(tr("Name"))
        lab.setStyleSheet(f"color:{L.GOLD};font-weight:600;")
        head.addWidget(lab)
        self.f_name = QLineEdit(ty["name"] if ty is not None else "")
        self.f_name.setPlaceholderText(
            tr("For example «Slab 20»") if kind == "slab"
            else tr("For example «Exterior 25»"))
        self.f_name.setMaxLength(40)
        head.addWidget(self.f_name, 1)
        lay.addLayout(head)
        slab = kind == "slab"
        if self.editing and n:
            who = (tr("1 slab of this type changes with it") if slab
                   else tr("1 wall of this type changes with it")) \
                if n == 1 else \
                (tr("{n} slabs of this type change with it", n=n) if slab
                 else tr("{n} walls of this type change with it", n=n))
        elif from_sel:
            who = (tr("Starts from the slab selected — it becomes of this "
                      "type") if slab else
                   tr("Starts from the wall selected — it becomes of this "
                      "type"))
        else:
            who = ""
        if who:
            w = QLabel(who)
            w.setStyleSheet("background:#2a2620;border:1px solid #5a4630;"
                            "border-radius:5px;padding:5px 8px;"
                            "color:#e9d6b8;")
            lay.addWidget(w)
        body = QHBoxLayout()
        body.setSpacing(14)
        left = QVBoxLayout()
        self.fold_layers = L.Fold(tr("Layers"))
        self._rows_host = QWidget()
        self._rows = QVBoxLayout(self._rows_host)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.setSpacing(4)
        self.fold_layers.box.addWidget(self._rows_host)
        add = QHBoxLayout()
        for (text, tip, _n), at in zip(self.LW["add"], (0, -1)):
            b = QPushButton(tr(text))
            b.setObjectName("axqChip")
            b.setToolTip(tr(tip))
            b.clicked.connect(lambda _c=False, at=at: self._add_layer(at))
            add.addWidget(b)
        add.addStretch(1)
        self.l_total = QLabel()
        add.addWidget(self.l_total)
        self.fold_layers.box.addLayout(add)
        left.addWidget(self.fold_layers)
        self.frame_box = None
        if kind == "wall":               # its core: solid or a frame
            from .framebox import FrameBox
            self.frame_box = FrameBox(
                ty.get("frame") if ty is not None else frame,
                lambda: self._build_rows())
            left.addWidget(self.frame_box)
        mats = kind == "wall" and doc is not None
        left.addWidget(L.hint(
            tr("Top first: the finished floor. The core carries; each "
               "finish's material: the slab's window, «Material».")
            if kind == "slab" else
            tr("Outside at the top, inside at the bottom. The core is the "
               "structure; what each layer is made of: the «Material» tab "
               "— every wall of the type wears it.") if mats else
            tr("Outside at the top, inside at the bottom. The core is the "
               "structure; each finish's material: the wall's window, "
               "«Material».")))
        left.addStretch(1)
        body.addLayout(left, 1)
        right = QVBoxLayout()
        cap = QLabel(tr("Its section"))
        cap.setStyleSheet(f"color:{L.MUTED};font-size:11px;")
        right.addWidget(cap)
        self.cut = L.Drawing(L.draw_layers_cut, 210, 280)
        self.cut.set(sides=self.LW["sides"])
        right.addWidget(self.cut)
        right.addStretch(1)
        body.addLayout(right)
        self.tabs = None
        if mats:
            # its layers / what they are made of (25/11/2026, his ask: the
            # type's materials in its own window — a wall drawn only to be
            # painted, then deleted, took the look away)
            self.tabs = L.Tabs()
            lay.addWidget(self.tabs.bar)
            page = QWidget()
            page.setLayout(body)
            self.tabs.addTab(page, tr("Layers"), "build")
            self._mat_page = QWidget()
            self._mat_box = QVBoxLayout(self._mat_page)
            self._mat_box.setContentsMargins(0, 4, 0, 0)
            self.tabs.addTab(self._mat_page, tr("Material"), "material")
            self.tabs.currentChanged.connect(self._mat_shown)
            lay.addWidget(self.tabs.stack, 1)
        else:
            lay.addLayout(body, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        L.ok_button(bb)
        bb.button(QDialogButtonBox.Ok).setText(
            tr("Save") if self.editing else tr("Create"))
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._build_rows()

    # what the borrowed rows call on a wall's window ---------------------------------
    def _type_gate(self) -> None:          # (no type to leave: it IS one)
        pass

    def _show_type(self) -> None:
        pass

    def _t_box(self):
        return self._tot

    def _layers_refresh(self) -> None:
        if getattr(self, "cut", None) is None:
            return
        self.cut.set(layers=[dict(la) for la in self.layers],
                     frame=self.frame_box.value() if self.frame_box
                     else None)

    # the «Material» tab (a wall type) -----------------------------------------------
    def _mat_sig_now(self):
        """What the tab's parts are made from: the layers' ids, names,
        roles; the frame."""
        return (tuple((la.get("id"), la.get("name"), la.get("role"))
                      for la in self.layers),
                repr(self.frame_box.value() if self.frame_box else None))

    def _mat_keep(self) -> None:
        """What the tab shown picked, kept (it is made again when the
        layers change)."""
        t = self.mat
        if t is not None:
            for p, _l in t.parts:
                if t.now.get(p) != t.start.get(p):
                    self.picked[p] = t.now.get(p)

    def _mat_shown(self, i: int) -> None:
        """The tab in front: made (again) for the layers as they are now —
        what was picked stays on the parts still there."""
        if self.tabs is None or self.tabs.stack.widget(i) is not \
                self._mat_page:
            return
        sig = self._mat_sig_now()
        if self.mat is not None and sig == self._mat_sig:
            return
        from . import materials as M
        self._mat_keep()
        if self.mat is not None:
            self.mat.widget.setParent(None)
            self.mat.widget.deleteLater()
        d = M.type_doc(self.doc, self.ty_id, self.layers,
                       self.frame_box.value() if self.frame_box else None,
                       self.f_name.text().strip())
        d = M.with_type_look(d, self.ty_id or M.NEW_TYPE, self.look)
        t = M.MaterialTab("wall", M.TYPE_WALL, d, for_type=True)
        for p, _l in t.parts:
            if p in self.picked:
                t.now[p] = self.picked[p]
        t._show()
        self._mat_box.addWidget(t.widget, 1)
        self.mat, self._mat_sig = t, sig

    def picked_look(self) -> tuple[dict, list]:
        """(the type's look as saved, the parts picked here)."""
        from . import materials as M
        self._mat_keep()
        ty = {"layers": self.layers,
              "frame": self.frame_box.value() if self.frame_box else None}
        ok = M.type_parts(ty)
        picked = {p: r for p, r in self.picked.items() if p in ok}
        return M.type_look(self.look, picked, ty), sorted(picked)

    # ---------------------------------------------------------------------------------
    def _ok(self) -> None:
        if not self.f_name.text().strip():
            self.f_name.setStyleSheet(f"border:1px solid {L.ORANGE};")
            self.f_name.setFocus()
            return
        self.accept()

    def result(self) -> dict:
        ls = [dict(la) for la in self.layers]
        return {"name": self.f_name.text().strip()[:40], "layers": ls,
                "t": round(sum(float(la["t"]) for la in ls), 4),
                "frame": self.frame_box.value() if self.frame_box else None}
