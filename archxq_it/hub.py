# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The top hub: the sovereign switch and the phases (horizontal).

Hovering a phase drops its submenu (vertical) under it — no click needed;
leaving both the phase and the submenu folds it after a short grace, so
the pointer can travel from the phase down into the menu. Clicking a phase
makes it the current one; clicking a submenu item picks that element (and
its phase, when the item belongs to another reachable phase).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .i18n import N_, tr
from .phases import ELEMENTS, MENU, PHASES, TOOLS
from .style import CSS

MARK = {"done": "✔", "current": "●", "open": "○", "locked": "○"}
SITE = "https://www.xq.com.br/archxq-it"   # ArchXQ IT's page (beta)
#: the Reference Generator's row — here, not imported from refgenui: the
#: Lite ships without refgen / refgenui (Pro code, his call 28/11/2026) and
#: still shows the row with its «· PRO»
REFGEN_TEXT = N_("Reference Generator (IMG · PDF)…")


def _pro_mark(element: str | None) -> str:
    """The Lite's small «PRO» after an element only the Pro draws (shown,
    never hidden: a Lite that hides them looks poor)."""
    from . import edition
    from .phases import is_pro
    return "   · PRO" if edition.lite() and is_pro(element) else ""


def _refgen_action(menu, owner, element: str):
    """The menu's «Reference Generator (IMG · PDF)…»: a row in a square
    outline — clicked, the menu closes and the window opens."""
    from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget, QWidgetAction

    act = QWidgetAction(menu)
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(4, 3, 4, 3)
    b = QPushButton(tr(REFGEN_TEXT) + _pro_mark(element))
    b.setObjectName("axq_refgen")
    b.setCursor(Qt.PointingHandCursor)
    b.setToolTip(tr("Make a clean plan of the levels — walls, openings, "
                    "dimensions, your colour — as a PDF or an image, to "
                    "use as a reference"))
    b.setStyleSheet(
        "QPushButton#axq_refgen { color: #e8eaed; background: transparent;"
        " border: 1px solid #2f7df6; border-radius: 0px;"
        " padding: 5px 18px; text-align: left; }"
        "QPushButton#axq_refgen:hover { background: rgba(47, 111, 179, 170);"
        " color: white; }")

    def go() -> None:
        menu.close()
        owner.io_action("refgen")
    b.clicked.connect(go)
    lay.addWidget(b)
    act.setDefaultWidget(box)
    return act


class Hub(QFrame):
    GAP = 4
    GRACE_MS = 280

    def __init__(self, owner, mode: str) -> None:
        super().__init__()
        self.owner = owner
        self.mode = mode              # "viewport" | "toolbar"
        self.bar = None               # host toolbar, in "toolbar" mode
        self._buttons: dict[str, QPushButton] = {}
        self._anchor: QPushButton | None = None
        self._sub_phase: str | None = None
        self.setObjectName("axq_hub")
        self.setStyleSheet(CSS)

        # -- the row ----------------------------------------------------------
        self.row = QFrame(self)
        self.row.setObjectName("axq_row")
        row = QHBoxLayout(self.row)
        row.setContentsMargins(4, 4, 6, 4)
        row.setSpacing(2)

        self.power = QToolButton()
        self.power.setObjectName("axq_power")
        self.power.setText("⏻  ArchXQ")
        self.power.setCheckable(True)
        self.power.setToolTip("Enter / leave the ArchXQ environment "
                              "(the model is not changed)")
        self.power.toggled.connect(owner.set_active)
        # (its right-click «placement» menu is gone: ONE interface, over the
        # 3D view — his call, 2026-10-07)
        row.addWidget(self.power)
        # the version, always in sight (idea #3, Sept — to follow a
        # tutorial, to tell support): a quiet label; a click = the About
        from .about import _version, version_line
        ver = _version()
        self.ver = QToolButton()
        self.ver.setObjectName("axq_ver")
        self.ver.setText("dev" if ver.startswith("dev") else "v" + ver)
        self.ver.setStyleSheet(
            "QToolButton#axq_ver { color: #9aa5b1; font-size: 11px; "
            "border: none; background: transparent; padding: 0 4px; }"
            "QToolButton#axq_ver:hover { color: #d6d9dd; }")
        self.ver.setCursor(Qt.PointingHandCursor)
        try:
            self.ver.setToolTip(version_line())   # names and numbers only
        except Exception:  # noqa: BLE001 — the label alone
            pass
        self.ver.clicked.connect(lambda: self._about(self.ver))
        row.addWidget(self.ver)

        self.env = QWidget()                  # everything hidden when off
        env = QHBoxLayout(self.env)
        env.setContentsMargins(6, 0, 0, 0)
        env.setSpacing(2)
        self.phases = QHBoxLayout()
        self.phases.setSpacing(1)
        env.addLayout(self.phases)
        # (the level you work on is picked in the levels strip — N)
        # import / export: a menu on hover (the place in or out of the
        # 3D view went to the Settings — his call, 2026-10-02)
        from PySide6.QtCore import QSize
        from PySide6.QtWidgets import QMenu

        from . import icons
        from .optionsbar import hover_menu
        io = QToolButton()
        io.setObjectName("axq_swap")
        io.setIcon(icons.icon("io"))
        io.setIconSize(QSize(18, 18))
        io.setToolTip("Import / export")
        menu = QMenu(io)
        menu.setObjectName("axq_menu")
        menu.setStyleSheet(CSS)
        for key, text, el in (("import_dxf", "Import DXF → walls…",
                               "wall_import"),
                              ("ref", "Image or PDF on this level…",
                               "reference"), ("refgen", None, "export"),
                              (None, None, None),
                              ("pdf", "Export sheets to PDF…", "export"),
                              ("dxf", "Export drawings to DXF…", "export"),
                              ("quantities", "Export quantities (CSV)…",
                               "export")):
            if key is None:
                menu.addSeparator()
                continue
            if key == "refgen":
                # the Reference Generator (PLANO_PLANTA_LIMPA.md): a tool of
                # its own, by the import it feeds — set apart by a SQUARE
                # outline (his call, 26/11: not rounded, not documentation)
                menu.addAction(_refgen_action(menu, owner, el))
                continue
            menu.addAction(text + _pro_mark(el)).triggered.connect(
                lambda _=False, k=key: owner.io_action(k))
        hover_menu(io, menu)
        self._io_menu = menu
        env.addWidget(io)
        web = QToolButton()
        web.setObjectName("axq_swap")
        web.setIcon(icons.icon("web"))
        web.setIconSize(QSize(18, 18))
        web.setToolTip("About ArchXQ IT — version, site, manual, support")
        # «About» (his idea, 2026-10-04): the site is one of its links
        web.clicked.connect(lambda: self._about(web))
        env.addWidget(web)
        # guide lines — IngeTrazo's own, from inside ArchXQ (his ask,
        # 2026-10-05): make one, delete one, delete all; a menu on hover
        gd = QToolButton()
        gd.setObjectName("axq_swap")
        gd.setIcon(icons.icon("guides"))
        gd.setIconSize(QSize(18, 18))
        gd.setToolTip("Guide lines — to place things at exact distances")
        gmenu = QMenu(gd)
        gmenu.setObjectName("axq_menu")
        gmenu.setStyleSheet(CSS)
        gmenu.addAction("Guide line  (T)").triggered.connect(
            lambda: owner.guide_action("tape"))
        a_one = gmenu.addAction("Delete a guide")
        a_one.triggered.connect(lambda: owner.guide_action("erase"))
        gmenu.addSeparator()
        a_all = gmenu.addAction("Delete all guides")
        a_all.triggered.connect(lambda: owner.guide_action("all"))

        def _count() -> None:              # how many there are, when it opens
            from .guidetools import guides
            n = len(guides(owner.viewport))
            a_all.setText(tr("Delete all guides") + f"  ({n})")
            a_one.setEnabled(n > 0)
            a_all.setEnabled(n > 0)
        gmenu.aboutToShow.connect(_count)
        hover_menu(gd, gmenu)
        self._guide_menu = gmenu
        env.addWidget(gd)
        # the plan grid's pull, on / off (his ask, 2026-10-02)
        from . import prefs
        snap = QToolButton()
        snap.setObjectName("axq_swap")
        snap.setCheckable(True)
        snap.setChecked(bool(prefs.get("grid_snap")))
        snap.setIcon(icons.icon("grid_snap"))
        snap.setIconSize(QSize(18, 18))
        snap.setToolTip("Snap to the plan grid — on / off (in the plan view; "
                        "ends and edges snap first)")
        snap.toggled.connect(owner.set_grid_snap)
        self.grid_snap = snap
        env.addWidget(snap)
        gear = QToolButton()
        gear.setObjectName("axq_gear")
        gear.setText("⚙")
        gear.setToolTip("ArchXQ settings")
        gear.clicked.connect(owner.open_settings)
        env.addWidget(gear)
        # the AI (aiarch.py, Pro): at the far right of the bar, its own window
        from . import edition
        if not edition.lite():
            ai = QToolButton()
            ai.setObjectName("axq_ai")
            pic, size = icons.ai_badge()
            ai.setIcon(pic)
            ai.setIconSize(size)
            ai.setAccessibleName("AI")
            ai.setToolTip("ArchXQ AI — ask in your own words, see what changes, "
                          "apply")
            ai.clicked.connect(owner.open_ai)
            env.addWidget(ai)
        row.addWidget(self.env)

        # -- the hover submenu ------------------------------------------------
        self.sub = QFrame(self)
        self.sub.setObjectName("axq_sub")
        self.sub.setStyleSheet(CSS)       # it may be re-parented (toolbar)
        self.sub_lay = QVBoxLayout(self.sub)
        self.sub_lay.setContentsMargins(4, 4, 4, 4)
        self.sub_lay.setSpacing(1)
        self.sub.installEventFilter(self)
        self.sub.hide()
        self._close_timer = QTimer(self)
        self._close_timer.setSingleShot(True)
        self._close_timer.timeout.connect(self._maybe_close)

    def _about(self, button) -> None:
        from .about import show_about
        show_about(self.owner, button)

    def set_update(self, version: str) -> None:
        """An orange dot on «⏻ ArchXQ» while a newer Pro waits (updater.py);
        "" takes it away."""
        dot = getattr(self, "_upd_dot", None)
        if not version:
            if dot is not None:
                dot.hide()
            self.power.setToolTip("Enter / leave the ArchXQ environment "
                                  "(the model is not changed)")
            return
        if dot is None:
            dot = self._upd_dot = QLabel(self.power)
            dot.setFixedSize(8, 8)
            from .look import ACCENT
            dot.setStyleSheet(f"background: {ACCENT}; border-radius: 4px;")
            dot.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        dot.move(self.power.width() - 10, 2)
        dot.show()
        dot.raise_()
        self.power.setToolTip(f"ArchXQ IT {version} is available — "
                              "About (the globe) ▸ Update")

    @staticmethod
    def _open_site() -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(SITE))

    # ---- on / off ------------------------------------------------------------
    def set_on(self, on: bool) -> None:
        self.env.setVisible(on)
        if not on:
            self.close_sub()
        self.relayout()
        QTimer.singleShot(0, self.relayout)

    # ---- phases --------------------------------------------------------------
    def fill(self, rows: list[tuple[str, str, str]]) -> None:
        """rows = [(key, label, state)], left to right."""
        self.close_sub()
        # off the bar NOW (hidden: until the loop deletes them they were
        # drawn under the new ones) — but destroyed only by deleteLater: the
        # phase clicked may be the very button whose click runs this
        self._trash = []
        while self.phases.count():
            w = self.phases.takeAt(0).widget()
            if w is not None:
                w.hide()
                self._trash.append(w)
                w.deleteLater()
        self._buttons.clear()
        for i, (key, label, state) in enumerate(rows):
            if i:
                sep = QLabel("›")
                sep.setObjectName("axq_sep")
                self.phases.addWidget(sep)
            b = QPushButton(f"{MARK[state]}  {tr(label)}")
            b.setFlat(True)
            b.setProperty("axq", "phase")
            b.setProperty("state", state)
            b.setProperty("phase", key)
            b.setEnabled(state != "locked")
            # no tooltip on an open phase: it popped up over its own
            # submenu and stood in the way of the clicks (his screen,
            # 2026-10-05) — the submenu says what the phase holds
            if state == "locked":
                b.setToolTip("Locked — finish the phases before it")
            b.clicked.connect(lambda _=False, k=key: self.owner.go(k))
            b.installEventFilter(self)
            self.phases.addWidget(b)
            self._buttons[key] = b
        if rows:
            # «Tools ▾» (his call, 2026-10-29): apart from the phases — no ✔,
            # its name alone (the bar is full); a drop-down of tools
            sep = QLabel("│")
            sep.setObjectName("axq_sep")
            self.phases.addWidget(sep)
            b = QPushButton(tr(TOOLS.label) + "  ▾")
            b.setFlat(True)
            b.setProperty("axq", "phase")
            b.setProperty("state", "current" if self.owner.element
                          in TOOLS.elements else "open")
            b.setProperty("phase", TOOLS.key)
            b.clicked.connect(lambda _=False: self.open_sub(TOOLS.key))
            b.installEventFilter(self)
            self.phases.addWidget(b)
            self._buttons[TOOLS.key] = b
        self.relayout()
        QTimer.singleShot(0, self.relayout)

    # ---- hover submenu -------------------------------------------------------
    def open_sub(self, key: str) -> None:
        btn = self._buttons.get(key)
        if btn is None or not btn.isEnabled() or not self.owner.active:
            return
        self._close_timer.stop()
        if self._sub_phase != key:
            while self.sub_lay.count():
                w = self.sub_lay.takeAt(0).widget()
                if w is not None:
                    w.deleteLater()
            tools = key == TOOLS.key
            keys = TOOLS.elements if tools else \
                MENU.get(key, PHASES[key].elements)
            for ekey in keys:
                it = QPushButton(tr(ELEMENTS[ekey].label) + _pro_mark(ekey))
                it.setFlat(True)
                it.setCheckable(True)
                it.setChecked((tools or key == self.owner.current)
                              and ekey == self.owner.element)
                if ekey == "project_settings" and not self._has_project():
                    it.setEnabled(False)     # nothing to edit yet
                    it.setToolTip("No project yet: «New project» starts one")
                it.setProperty("axq", "item")
                it.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                it.clicked.connect(
                    lambda _=False, p=key, e=ekey: self._pick(p, e))
                self.sub_lay.addWidget(it)
            self._sub_phase = key
        self._anchor = btn
        self.sub.show()
        self.sub.raise_()
        self.relayout()
        QTimer.singleShot(0, self.relayout)

    def _has_project(self) -> bool:
        try:
            from . import model
            return model.has_project(self.owner.doc())
        except Exception:  # noqa: BLE001 — no document: as without one
            return False

    def close_sub(self) -> None:
        self._close_timer.stop()
        self._sub_phase = None
        self._anchor = None
        if self.sub.isVisible():
            self.sub.hide()
            self.relayout()

    def _pick(self, phase: str, element: str) -> None:
        self.close_sub()
        if phase == TOOLS.key:              # a tool: the phase stays
            # (after the list is gone and the view under it drawn again —
            # the tool takes a moment to start: his screen, 29/10)
            QTimer.singleShot(30, lambda: self.owner.pick_tool(element))
            return
        self.owner.pick(phase, element)

    def _maybe_close(self) -> None:
        if self.sub.underMouse():
            return
        if any(b.underMouse() for b in self._buttons.values()):
            return
        self.close_sub()

    def eventFilter(self, obj, event) -> bool:
        et = event.type()
        if obj is self.sub:
            if et == QEvent.Enter:
                self._close_timer.stop()
            elif et == QEvent.Leave:
                self._close_timer.start(self.GRACE_MS)
            return False
        key = obj.property("phase") if hasattr(obj, "property") else None
        if key:
            if et == QEvent.Enter:
                self.open_sub(key)
            elif et == QEvent.Leave:
                self._close_timer.start(self.GRACE_MS)
            return False
        # toolbar mode: the window moved things around — re-hang the menu
        if et in (QEvent.Resize, QEvent.Move):
            QTimer.singleShot(0, self.relayout)
        return False

    # ---- geometry ------------------------------------------------------------
    def relayout(self) -> None:
        if not self.owner.alive:
            return
        for w in self.findChildren(QWidget) + self.sub.findChildren(QWidget):
            w.ensurePolished()
        self.row.layout().activate()
        self.row.adjustSize()
        self.row.move(0, 0)
        dot = getattr(self, "_upd_dot", None)
        if dot is not None and dot.isVisible():
            dot.move(self.power.width() - 10, 2)
        w, h = self.row.width(), self.row.height()
        btn = self._anchor
        show_sub = self.sub.isVisible() and btn is not None
        if show_sub:
            self.sub.layout().activate()
            self.sub.adjustSize()
            self.sub.resize(max(self.sub.width(), btn.width()),
                            self.sub.height())
        if self.mode == "toolbar":
            self.setFixedSize(w, h)
            if show_sub and self.bar is not None:
                host = self.sub.parentWidget()
                x = btn.mapTo(host, QPoint(0, 0)).x()
                y = self.bar.mapTo(host, QPoint(0, self.bar.height())).y()
                self.sub.move(x, y + self.GAP)
                self.sub.raise_()
            return
        if show_sub:
            x = btn.mapTo(self, QPoint(0, 0)).x()
            self.sub.move(x, h + self.GAP)
            w = max(w, x + self.sub.width())
            h = h + self.GAP + self.sub.height()
        self.resize(w, h)
        self.raise_()
