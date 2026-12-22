# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The ONE place that touches IngeTrazo internals.

IngeTrazo's extension API is 0.x: when an update moves something, only
this file should need fixing. Everything else in ArchXQ talks to these
helpers, never to ``views.*`` / ``core.*`` directly.
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt, QTimer

#: IngeTrazo version this prototype was written against.
TESTED_WITH = "0.5.7"      # (0.3.x → 0.5.6.1 → 0.5.7, 2026-09-30: no changes needed)

_AREAS = {"top": Qt.TopToolBarArea, "left": Qt.LeftToolBarArea,
          "bottom": Qt.BottomToolBarArea, "right": Qt.RightToolBarArea}


#: ArchXQ's own key for its data in the document — never the loader's
#: file name (the host keys an extension by the file that loaded it).
KEY = "archxq"


def make_app(window, key: str = KEY):
    """An ExtensionApp for a live window (dev reload path; at startup the
    host hands us one through ``setup(app)``)."""
    from views.extension_api import ExtensionApp
    return ExtensionApp(window, key)


def own_key(app) -> str:
    """Make ``app`` read and write ArchXQ's data under ``KEY``, whatever
    file loaded us. Returns the key the host gave (for ``adopt_data``)."""
    old = app.key
    app.key = KEY
    return old


def adopt_data(app, old: str) -> None:
    """Data a file keeps under the loader's key (saved before ``own_key``)
    moves to ``KEY`` in memory; the file changes on its next save."""
    if not old or old == KEY:
        return
    data = getattr(app.scene, "plugin_data", None)
    if isinstance(data, dict) and old in data and KEY not in data:
        data[KEY] = data.pop(old)


# ---- Placement of the ArchXQ pieces ------------------------------------------
def place(viewport, widget, placement: str, area: str, css: str = "",
          new_line: bool = True):
    """Put one ArchXQ piece (top hub, left strip, bottom view bar) where
    the placement says. Returns the host toolbar it went into, or None.

    "viewport": the widget becomes a child of the 3D view (QOpenGLWidget
    composes child widgets); the caller positions it.
    "toolbar": the widget goes into a toolbar of its own in the window's
    ``area`` ("top" on a new row under the host's toolbars, "left" beside
    the host's drawing tools, "right" between the 3D view and the side
    tray, "bottom" over the status bar). ``new_line=False``: in the same
    row / column as the piece placed there before (one under the other)."""
    if placement == "viewport":
        widget.setParent(viewport)
        widget.show()
        widget.raise_()
        return None
    if placement != "toolbar":
        raise ValueError(f"unknown placement {placement!r}")
    from PySide6.QtWidgets import QToolBar
    window = viewport.window()
    bar = QToolBar(f"ArchXQ {area}")
    bar.setObjectName(f"archxq_bar_{area}")
    bar.setProperty("axq", "bar")
    bar.setProperty("area", area)
    bar.setMovable(False)
    bar.setFloatable(False)
    if area in ("left", "right"):
        bar.setOrientation(Qt.Vertical)
    if css:
        bar.setStyleSheet(css)
    if new_line and area in ("top", "left", "right"):
        # a row (top) / column (left) of its own, next to the 3D view
        window.addToolBarBreak(_AREAS[area])
    window.addToolBar(_AREAS[area], bar)
    bar.addWidget(widget)
    widget.show()
    return bar


def add_ext_menu(app, title: str, entries):
    """ArchXQ's own submenu in the host's Extensions menu (API 2:
    ``add_menu``). entries: [(text, fn, tip, checked | None) | None=line].
    Returns the QMenu and its checkable actions by text."""
    menu = app.add_menu(title) if hasattr(app, "add_menu") else None
    acts = {}
    if menu is None:
        return None, acts
    for e in entries:
        if e is None:
            menu.addSeparator()
            continue
        text, fn, tip, checked = e
        a = menu.addAction(text)
        a.setStatusTip(tip)
        a.setToolTip(tip)
        if checked is not None:
            a.setCheckable(True)
            a.setChecked(bool(checked))
        # run once the menu has closed: an action that relays the window
        # out (switching ArchXQ on / off) while the menu bar is still in
        # its popup state could leave it unable to open File on the first
        # click (a Pro buyer's report, 2026-10-07)
        a.triggered.connect(
            lambda _=False, f=fn: QTimer.singleShot(0, f))
        acts[text] = a
    return menu, acts


def remove_ext_menu(menu) -> None:
    """Take ArchXQ's submenu out (dev reload builds it again)."""
    import shiboken6
    if menu is None or not shiboken6.isValid(menu):
        return
    act = menu.menuAction()
    for w in list(act.associatedObjects()):
        try:
            w.removeAction(act)
        except Exception:  # noqa: BLE001
            pass
    menu.deleteLater()


def remove_overlay(viewport, fn) -> None:
    """Take an overlay back out (the API adds, never removes: without
    this every dev reload leaves one behind)."""
    for name in ("_ext_overlays",):
        lst = getattr(viewport, name, None)
        if isinstance(lst, list):
            lst[:] = [f for f in lst if f != fn]


def set_view_flag(viewport, key: str, name: str, on) -> None:
    """What is shown (the buildable area, the fold lines…): kept in the
    document's ArchXQ data but written straight in — like a layer's eye,
    never an undo step."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    view = dict(doc.get("view") or {})
    view[name] = None if on is None else bool(on)
    doc["view"] = view
    data[key] = doc
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    viewport.update()


def set_hidden_ids(viewport, key: str, ids) -> None:
    """The ArchXQ elements hidden (by their ids — the groups are made anew
    at every rebuild): kept in the document's data, written straight in
    like a layer's eye, never an undo step."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    doc["hidden_ids"] = sorted({str(i) for i in ids if i})
    data[key] = doc
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    viewport.update()


def set_hidden_parts(viewport, key: str, parts: dict) -> None:
    """The parts of each level switched off in its window («Show»): {level
    id: [part keys]} — view state, written straight in, never an undo
    step."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    doc["hidden_parts"] = {lv: sorted(p) for lv, p in parts.items() if p}
    data[key] = doc
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    viewport.update()


def set_guides_off(viewport, key: str, store: dict) -> None:
    """The guide lines set aside per level ({level id: [guide dicts]}) —
    view state, written straight in, never an undo step."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    doc["guides_off"] = {lv: gs for lv, gs in store.items() if gs}
    data[key] = doc
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    viewport.update()


def set_ghosts(viewport, key: str, ids) -> None:
    """The levels drawn as a ghost in the plan — view state, written
    straight in, never an undo step."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    doc["ghosts"] = sorted({str(i) for i in ids if i})
    data[key] = doc
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    viewport.update()


def set_sheets(viewport, key: str, ids) -> None:
    """The levels whose guide sheet shows in 3D (levelsheet.py) — view
    state, written straight in, never an undo step (as the ghosts)."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    doc["sheets"] = sorted({str(i) for i in ids if i})
    data[key] = doc
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    viewport.update()


def set_ref_off(viewport, key: str, ids) -> None:
    """The levels whose reference is switched off (refs.py) — view state,
    written straight in, never an undo step (as the guide sheets)."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    doc["ref_off"] = sorted({str(i) for i in ids if i})
    data[key] = doc


def set_ref_ghost(viewport, key: str, pct: int) -> None:
    """How strong a ghost level's references are over the plan (%) — view
    state, written straight in, never an undo step (as the ghosts)."""
    data = viewport.scene.plugin_data
    doc = dict(data.get(key) or {})
    doc["ref_ghost"] = max(0, min(100, int(pct)))
    data[key] = doc


def show_folds(viewport, group, corners, breaks, on: bool) -> None:
    """Fold lines drawn or not on the plot's surface, without rebuilding
    it: their edges hard (drawn) or soft (not)."""
    if group is None:
        return
    keep = {frozenset(b) for b in breaks}
    xy = {(round(x, 4), round(y, 4)): i for i, (x, y) in enumerate(corners)}
    for e in group.mesh.edges:
        i = xy.get((round(e.a.x(), 4), round(e.a.y(), 4)))
        j = xy.get((round(e.b.x(), 4), round(e.b.y(), 4)))
        # only the top has diagonals (the bottom is one flat face, the
        # sides' uprights join a corner to itself)
        if i is not None and j is not None and frozenset((i, j)) in keep:
            e.soft = not on
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    touch_scene(viewport)               # (its caches: see set_hidden)
    fresh_frame(viewport)


def remove_toolbar(window, toolbar) -> None:
    if toolbar is None:
        return
    window.removeToolBar(toolbar)
    toolbar.deleteLater()


def remove_dock(window, dock) -> None:
    import shiboken6
    if dock is None or not shiboken6.isValid(dock):
        return                     # never built, or already gone
    docks = getattr(window, "_extension_docks", None)
    if isinstance(docks, list) and dock in docks:
        docks.remove(dock)
    elif isinstance(docks, dict):
        for k, v in list(docks.items()):
            if v is dock:
                del docks[k]
    window.removeDockWidget(dock)
    dock.deleteLater()


def show_host_properties(window) -> None:
    """Bring the host's Properties tab to the front of the side tray."""
    from PySide6.QtWidgets import QDockWidget
    dock = window.findChild(QDockWidget, "tray_properties")
    if dock is not None:
        dock.raise_()


# ---- Tools ------------------------------------------------------------------------
def activate_tool(viewport, tool) -> None:
    try:                                  # its status line in the language
        from .i18n import wrap_status
        wrap_status(tool)
    except Exception:  # noqa: BLE001
        pass
    viewport.set_active_tool(tool)
    viewport.setFocus()


_HOST_REACH = None


def restore_snap_reach(viewport) -> None:
    """The host's own magnets back (ArchXQ leaving, a reload)."""
    if _HOST_REACH is not None:
        set_snap_reach(viewport, *_HOST_REACH)


def set_snap_reach(viewport, point_px=None, edge_px=None):
    """How far (pixels) the host's snapping pulls the cursor to points and
    to edges. → the previous values, to put back."""
    before = (getattr(viewport, "snap_threshold_px", None),
              getattr(viewport, "edge_snap_threshold_px", None))
    global _HOST_REACH
    if _HOST_REACH is None:
        _HOST_REACH = before                 # the host's own, kept once
    if point_px is not None and before[0] is not None:
        viewport.snap_threshold_px = float(point_px)
    if edge_px is not None and before[1] is not None:
        viewport.edge_snap_threshold_px = float(edge_px)
    return before


def tool_cursor(viewport) -> None:
    """Give the 3D view back the active tool's pointer."""
    for name in ("_reassert_tool_cursor", "_apply_tool_cursor"):
        f = getattr(viewport, name, None)
        if callable(f):
            try:
                f()
            except Exception:  # noqa: BLE001
                pass
            return


#: the host's «Section Planes» switch (View menu), in its languages
SECTION_PLANES_WORDS = ("section planes", "planos de sección",
                        "planos de seccion", "planos de corte",
                        "schnittebenen")


def show_section_planes(viewport, on: bool) -> None:
    """The host's section planes seen or not — by its own «Section Planes»
    switch, so its menu's tick stays true (setting the scene's flag alone
    left it ticked)."""
    from PySide6.QtGui import QAction
    sc = viewport.scene
    for act in viewport.window().findChildren(QAction):
        if act.isCheckable() and act.text().replace("&", "").strip() \
                .lower() in SECTION_PLANES_WORDS:
            act.setChecked(on)              # (its «toggled» sets the flag)
            break
    if bool(getattr(sc, "show_section_planes", on)) != on:
        sc.show_section_planes = on
    viewport.update()


def back_to_select(viewport) -> None:
    """Leave the drawing tool the way the user would: pick Select."""
    from PySide6.QtGui import QAction
    for act in viewport.window().findChildren(QAction):
        if act.text().replace("&", "").strip().lower() == "select" \
                and act.isEnabled():
            act.trigger()
            return
    from tools.select import SelectTool
    viewport.set_active_tool(SelectTool())


def typed_value(viewport) -> str:
    """What the user is typing in the measurements box (VCB), or ""."""
    return str(getattr(viewport, "_value_buffer", "") or "")


def clear_typed(viewport) -> None:
    """Empty the measurements box (a value ArchXQ read itself)."""
    try:
        viewport._set_value_buffer("")
    except Exception:  # noqa: BLE001 — an older host: the attribute
        try:
            viewport._value_buffer = ""
        except Exception:  # noqa: BLE001
            pass


#: tests only: a unit to answer instead of the document's (tests/test_units)
UNIT_OVERRIDE = None


def doc_length_unit() -> str:
    """The open document's length unit (IngeTrazo 0.5.8+: «m», «mm»,
    «ft-in-frac»…); «m» on an older host."""
    if UNIT_OVERRIDE:
        return UNIT_OVERRIDE
    try:
        from core import units
        return str(units.model_unit())
    except Exception:  # noqa: BLE001 — before 0.5.8: metres
        return "m"


#: the document's length units shown in feet / inches (his ask, 2026-10-16:
#: American viewers' comments — metres only kept them out)
IMPERIAL = ("in", "ft", "ft-in", "in-frac", "ft-in-frac")


def imperial() -> bool:
    """The open document is in feet / inches."""
    return doc_length_unit() in IMPERIAL


#: the decimals a unit is shown with when chosen from ArchXQ's Settings
#: (IngeTrazo's own profiles: metres 2, millimetres 0, feet-inches 2)
_UNIT_PRECISION = {"m": 2, "cm": 1, "mm": 0}


def length_units() -> list:
    """[(code, label)] of the lengths a document can be in — IngeTrazo's
    own list; [] on a host without units (before 0.5.8)."""
    try:
        from core import units
        return [(c, str(units.unit_label(c))) for c in units.UNIT_CHOICES]
    except Exception:  # noqa: BLE001
        return []


def set_doc_length_unit(viewport, code: str, for_new: bool = False) -> None:
    """The open document's length unit, set as IngeTrazo's Preferences ▸
    Units does (his ask, 2026-10-20: people look for it in ArchXQ's
    Settings) — the same setting, saved in the file; its other choices
    (area, angles, decimal mark) stay. ``for_new``: new documents too."""
    from core import units
    scene = getattr(viewport, "scene", None)
    if scene is None:
        return
    cur = units.model_units_of(scene)
    if cur["length"] != code:
        chosen = dict(cur, length=code, precision=_UNIT_PRECISION.get(
            code, units.PROFILES["imperial"]["precision"]))
        units.apply_units(scene, chosen)
        scene.version += 1
        viewport.update()
    if for_new:
        units.remember_new_document_units(units.model_units_of(scene))


def fmt_len(m: float, decimals: int = 2, group: bool = False) -> str:
    """A length (metres) as the DOCUMENT shows it: «1.10 m» (as always, in
    a metres document), «3'7 5/16"» in feet-inches, «1100 mm»… — inside,
    everything stays in metres."""
    g = "," if group else ""
    u = doc_length_unit()
    if u == "m":
        return f"{m:{g}.{decimals}f} m"
    try:
        from core import units
        if UNIT_OVERRIDE:                # (tests: that unit, not the doc's)
            return str(units.format_length(float(m), u,
                                           int(units.model_precision())))
        return str(units.fmt_len(float(m)))
    except Exception:  # noqa: BLE001 — an older host: metres
        return f"{m:{g}.{decimals}f} m"


def fmt_wh(w: float, h: float, decimals: int = 2) -> str:
    """Two lengths: «1.20 × 2.10 m» / «3'11 1/4" × 6'10 11/16"»."""
    if doc_length_unit() == "m":
        return f"{w:.{decimals}f} × {h:.{decimals}f} m"
    return f"{fmt_len(w)} × {fmt_len(h)}"


def fmt_cm(m: float, decimals: int = 1) -> str:
    """A SMALL length shown in cm in a metres document («17.5 cm»: a
    riser, a frame) — in inches in a feet / inches one («6 7/8"»)."""
    u = doc_length_unit()
    if u == "m":
        return f"{m * 100:.{decimals}f} cm"
    if u in IMPERIAL:
        try:
            from core import units
            return str(units.format_length(
                float(m), "in-frac", int(units.model_precision())))
        except Exception:  # noqa: BLE001
            pass
    return fmt_len(m)


def fmt_cm2(a: float, b: float, decimals: int = 1) -> str:
    """Two small lengths: «5.0 × 7.0 cm» / «1 15/16" × 2 3/4"»."""
    if doc_length_unit() == "m":
        return f"{a * 100:.{decimals}f} × {b * 100:.{decimals}f} cm"
    return f"{fmt_cm(a)} × {fmt_cm(b)}"


def fmt_num(m: float, decimals: int = 2) -> str:
    """A length WITHOUT its unit (a label beside a dimension line, «1.10»):
    in feet / inches, «3'7 5/16"» (the marks say it)."""
    if doc_length_unit() == "m":
        return f"{m:.{decimals}f}"
    return fmt_len(m)


def fmt_level(m: float, decimals: int = 2, unit: bool = True) -> str:
    """A level / height, signed: «+3.20 m» / «+10'6"» (``unit`` False:
    «+3.20» — a metres document's label without its «m»)."""
    u = doc_length_unit()
    tail = " m" if unit else ""
    if u == "m":
        return f"{m:+.{decimals}f}{tail}"
    try:
        from core import units
        return str(units.format_signed_level(
            float(m), u, int(units.model_precision())))
    except Exception:  # noqa: BLE001
        return f"{m:+.{decimals}f}{tail}"


def fmt_volume(m3: float, decimals: int = 1, group: bool = True) -> str:
    """A volume (m³) as the document shows it: «12.5 m³» / «441.4 ft³»."""
    g = "," if group else ""
    u = doc_length_unit()
    if u == "m":
        return f"{m3:{g}.{decimals}f} m³"
    try:
        from core import units
        if UNIT_OVERRIDE:
            return str(units.format_volume(float(m3),
                                           units.volume_unit_for(u), 1))
        return str(units.fmt_volume(float(m3)))
    except Exception:  # noqa: BLE001
        return f"{m3:{g}.{decimals}f} m³"


def fmt_area(m2: float, decimals: int = 2, group: bool = False) -> str:
    """An area (m²) as the document shows it: «12.50 m²» / «134.55 ft²»
    (``group``: thousands with a comma, as some rows had)."""
    g = "," if group else ""
    u = doc_length_unit()
    if u == "m":
        return f"{m2:{g}.{decimals}f} m²"
    try:
        from core import units
        if UNIT_OVERRIDE:
            return str(units.format_area(float(m2), units.area_unit_for(u),
                                         2))
        return str(area_text(m2, decimals, units.model_units()))
    except Exception:  # noqa: BLE001
        return f"{m2:{g}.{decimals}f} m²"


def area_text(m2: float, decimals: int, settings: dict) -> str:
    """An area in the document's unit. Its precision is meant for lengths:
    walls in whole centimetres must not round a room's 6.24 m² to «6 m²»
    (a customer, 2026-11-05), so a large area unit keeps ``decimals``; small
    units (cm², mm², in²), and anything unknown, as the host writes them."""
    from core import units
    unit = settings.get("area") or units.area_unit_for(settings.get("length"))
    if unit not in ("m2", "ft2"):
        return str(units.fmt_area_with(float(m2), settings))
    try:
        keep = int(settings.get("precision", 0))
    except (TypeError, ValueError):
        keep = 0
    return str(units.format_area(float(m2), unit, max(decimals, keep)))


def parse_host_length(text: str):
    """A typed length read as IngeTrazo's value box reads it (0.5.8+): a
    bare number in the DOCUMENT's unit, «2'6"», «85cm»… → metres, or None
    (unreadable, or an older host)."""
    try:
        from core import units
        v = units.parse_length_field(text)
        return None if v is None else float(v)
    except Exception:  # noqa: BLE001
        return None


def to_pixel(viewport, x: float, y: float, z: float = 0.0):
    from PySide6.QtGui import QVector3D
    return viewport._world_to_pixel(QVector3D(x, y, z))


def vec(x: float, y: float, z: float = 0.0):
    from PySide6.QtGui import QVector3D
    return QVector3D(x, y, z)


# ---- Model objects ------------------------------------------------------------------
def find_group(viewport, uid: str):
    if not uid:
        return None
    try:
        return viewport.scene.groups_by_uid().get(uid)
    except Exception:  # noqa: BLE001
        return None


# ---- Layers (the host's tags): one per ArchXQ level, one for the terrain ----------
LAYER_PREFIX = "ArchXQ · "
TERRAIN_LAYER = LAYER_PREFIX + "Terrain"


def level_layer(name: str) -> str:
    return LAYER_PREFIX + name


def _layer(viewport, name: str):
    return next((L for L in viewport.scene.layers if L.name == name), None)


def ensure_layers(viewport, names) -> None:
    """The layers exist (a new one is visible). Not an undo step: like
    the host's own tags, layers are the drawing's organisation."""
    from core.layers import Layer
    for name in names:
        if _layer(viewport, name) is None:
            viewport.scene.layers.append(Layer(name))


def prune_layers(viewport, keep) -> None:
    """Drop ArchXQ's own layers that no level uses any more AND nothing
    sits on (left behind by an undone «+», say). Others' layers are never
    touched."""
    used = {getattr(g, "layer", None) for g in viewport.scene.groups}
    # (a level's references sit on a layer of their own: refs.py)
    used |= {getattr(im, "layer", None)
             for im in getattr(viewport.scene, "image_planes", None) or ()}
    gone = [L for L in viewport.scene.layers
            if L.name.startswith(LAYER_PREFIX) and L.name not in keep
            and L.name not in used]
    for L in gone:
        viewport.scene.layers.remove(L)
    if gone:
        _refresh_host_layers(viewport)


def layer_content(viewport, name: str) -> int:
    """How many things sit on a layer: groups (nested too), loose faces
    and edges. A level with anything on it is never deleted."""
    from core.layers import layer_of
    n = 0
    stack = list(viewport.scene.groups)
    while stack:
        g = stack.pop()
        if getattr(g, "layer", None) == name:
            n += 1
        stack.extend(getattr(g, "children", None) or [])
    mesh = viewport.scene.mesh
    for coll in (getattr(mesh, "faces", ()), getattr(mesh, "edges", ())):
        for e in coll:
            try:
                if layer_of(e) == name:
                    n += 1
            except Exception:  # noqa: BLE001
                pass
    return n


def layer_visible(viewport, name: str) -> bool:
    L = _layer(viewport, name)
    return True if L is None else bool(L.visible)


def shown(viewport, g) -> bool:
    """A group on screen: not hidden itself, and its layer (a level's eye
    in the levels strip) showing — his test, 29/10: openings of levels
    hidden by the eye were still picked in 3D, «fantasmas»."""
    if getattr(g, "hidden", False):
        return False
    name = getattr(g, "layer", None)
    return not name or layer_visible(viewport, name)


def set_layer_visible(viewport, name: str, on: bool) -> None:
    """Show / hide a layer — view state, kept in the file, not an undo
    step (the host's Layers panel works the same way)."""
    ensure_layers(viewport, [name])
    _layer(viewport, name).visible = bool(on)
    # what is SHOWN changed: the host's render caches must refresh, or
    # the geometry stays on screen until something else redraws it
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    _refresh_host_layers(viewport)
    touch_scene(viewport)               # (its caches: see set_hidden)
    fresh_picks(viewport)
    fresh_frame(viewport)


def fresh_picks(viewport) -> None:
    """The host's click index made anew at the next click. IngeTrazo
    0.6.4.1 keeps, besides its index, a memo of the groups it baked — and
    reuses it while its key (the geometry's version) is the same: one baked
    while a sheet's frame was drawn with the live view (a plan's cut, the
    other levels' layers left out — ``keep_style_in_renders``) stayed for
    the 3D view: only that level's 137 groups could be clicked, a wall of
    Level 1 on screen could not (his test, 29/11/2026: «não consigo clicar
    na parede»). Both dropped: ~2 ms, at the next click."""
    for name in ("_pick_index_cache", "_pick_static_memo"):
        if hasattr(viewport, name):
            try:
                setattr(viewport, name, None)
            except Exception:  # noqa: BLE001 — a cache less to drop
                pass


def fresh_frame(viewport) -> None:
    """The next frame drawn in full. The host keeps its last frame and
    gives it back while its key (camera, selection, scene) is the same —
    one kept scrambled stayed on screen until a click changed the
    selection (his screen, 29/10: Tools ▸ Along a path in the plan)."""
    if hasattr(viewport, "_frame_cache"):
        viewport._frame_cache = None
    viewport.update()


def set_hidden(viewport, groups, hidden: bool) -> None:
    """Hide / show objects — view state like a layer's eye: not an undo
    step, the render caches refreshed."""
    for g in groups:
        g.hidden = bool(hidden)
    bump = getattr(viewport.scene, "bump_view", None)
    if callable(bump):
        bump()
    # IngeTrazo 0.6 keeps its frame, its drawn chunks and its click index
    # while the scene's version is the same — what is hidden is not in
    # them: the walls stayed on screen with their chip off, then came back
    # as white ghosts nobody could click (his screens 01/11). Its own
    # «Hide» moves the version: so do we.
    touch_scene(viewport)
    fresh_picks(viewport)
    fresh_frame(viewport)


def select(viewport, groups, mode: str = "replace") -> None:
    """Select objects in the model the way a click would."""
    sc = viewport.scene
    if groups:
        sc.select(list(groups), mode=mode)
    elif mode == "replace":
        sc.clear_selection()
    viewport.update()


def selected_groups(viewport) -> list:
    return [e for e in viewport.scene.selection
            if type(e).__name__ == "Group"]


def loose_count(viewport) -> int:
    """Faces and edges drawn outside any group."""
    m = viewport.scene.mesh
    return len(getattr(m, "faces", ())) + len(getattr(m, "edges", ()))


def _refresh_host_layers(viewport) -> None:
    """Tell the host's Layers panel, if it listens, that layers changed."""
    for fn in ("refresh_layers", "layers_changed", "_refresh_layers"):
        f = getattr(viewport.window(), fn, None)
        if callable(f):
            try:
                f()
            except Exception:  # noqa: BLE001
                pass
            return


def save_doc_renaming(viewport, key: str, doc: dict, renames) -> None:
    """Store ``doc`` and rename layers ``[(old, new)]`` (and move what
    sits on them) as ONE undo step — a level renamed keeps its layer."""
    from core.history import Command, CompoundCommand, SetPluginDataCommand

    renames = [(a, b) for a, b in renames if a != b]

    class _Rename(Command):
        def _swap(self, scene, pairs) -> None:
            # in two steps through temporary names: a chain like
            # Level 2 → Level 3, Level 3 → Level 4 never collides
            def rename(a, b) -> None:
                for L in scene.layers:
                    if L.name == a:
                        L.name = b
                stack = list(scene.groups)
                while stack:
                    g = stack.pop()
                    if getattr(g, "layer", None) == a:
                        g.layer = b
                    stack.extend(getattr(g, "children", None) or [])
                # (a level's references: their layer follows its name)
                for im in getattr(scene, "image_planes", None) or ():
                    if getattr(im, "layer", None) == a:
                        im.layer = b
            for k, (a, _b) in enumerate(pairs):
                rename(a, f"\x00axq-tmp-{k}")
            for k, (_a, b) in enumerate(pairs):
                rename(f"\x00axq-tmp-{k}", b)

        def do(self, scene) -> None:
            self._swap(scene, renames)

        def undo(self, scene) -> None:
            self._swap(scene, [(b, a) for a, b in renames])

    cmds = [SetPluginDataCommand(key, doc)]
    if renames:
        cmds.insert(0, _Rename())
    viewport.history.execute(CompoundCommand(cmds))
    _refresh_host_layers(viewport)
    viewport.update()


def earcut(points, hole_starts=None):
    """The host's earcut: ``points`` = outer ring then each hole's, as
    (x, y); ``hole_starts`` = where each hole begins. → index triangles."""
    from core.triangulate import earcut as _earcut
    return _earcut([tuple(p) for p in points], list(hole_starts or []))


def arrangement(segments):
    """The host's planar arrangement on the ground plane: ``segments`` =
    [((x, y), (x, y))…], crossing / overlapping / touching as they like.
    → the minimal regions they make: [(outer, holes, inside_point)], every
    loop a list of (x, y)."""
    from core.arrangement import planar_arrangement, scan_interior_point
    from PySide6.QtGui import QVector3D as V
    segs = [(V(a[0], a[1], 0.0), V(b[0], b[1], 0.0)) for a, b in segments]
    out = []
    for outer, holes in planar_arrangement(segs, V(0, 0, 0), V(0, 0, 1)):
        o = [(p.x(), p.y()) for p in outer]
        hs = [[(p.x(), p.y()) for p in h] for h in holes]
        out.append((o, hs, scan_interior_point(o, hs)))
    return out


# ---- What an object IS: ArchXQ's record ON the group (API 2: group.ext) -----------
#: ``group.ext["archxq"] = {"type": "plot", …}`` — it survives save/open
#: and travels with copies; the name can be changed by the user freely.
EXT_KEY = "archxq"


def tag(group, kind: str, **data) -> None:
    ext = dict(getattr(group, "ext", None) or {})
    ext[EXT_KEY] = dict(data, type=kind)
    group.ext = ext


def kind_of(group) -> str | None:
    """ArchXQ's type of an object ("plot"…), or None for anything else."""
    rec = (getattr(group, "ext", None) or {}).get(EXT_KEY)
    return rec.get("type") if isinstance(rec, dict) else None


# ---- The viewport's right-click menu (API 2: add_context_menu) ----------------------
def add_context_menu(app, fn) -> None:
    """``fn(menu, selection)`` adds ArchXQ's entries to the right-click
    menu. Open dialogs through ``QTimer.singleShot(0, …)``."""
    if hasattr(app, "add_context_menu"):
        app.add_context_menu(fn)


def remove_context_menu(viewport, fn) -> None:
    """The API adds, never removes: take ours out (dev reload)."""
    lst = getattr(viewport.window(), "_ext_context_menus", None)
    if isinstance(lst, list):
        lst[:] = [f for f in lst if f != fn]


def add_pickable(app, viewport, pick, on_select, delete) -> bool:
    """ArchXQ's own items (an empty Opening's hole) selected with the
    host's Select tool — the extension API's pickables (issue #205): Esc,
    a click elsewhere and Supr are the host's. Ours first taken out (the
    API adds, never removes). False: a host without it."""
    remove_pickable(app, viewport)
    if not hasattr(app, "add_pickable"):
        return False
    app.add_pickable(pick, on_select, delete)
    return True


def remove_pickable(app, viewport) -> None:
    lst = getattr(viewport, "_ext_pickables", None)
    if isinstance(lst, list):
        lst[:] = [e for e in lst
                  if not (isinstance(e, dict) and e.get("key") == app.key)]


def take_pick(app, viewport, item) -> bool:
    """Our item selected (as a click on it would): after our own change,
    which drops the host's pick."""
    lst = getattr(viewport, "_ext_pickables", None) or []
    entry = next((e for e in lst if isinstance(e, dict)
                  and e.get("key") == app.key), None)
    if entry is None or not hasattr(viewport, "set_extension_pick"):
        return False
    viewport.set_extension_pick((entry, item))
    return True


def release_pick(app) -> None:
    if hasattr(app, "release_pick"):
        app.release_pick()


def pixel_ray(viewport, x: float, y: float):
    """(origin, unit direction) of the camera ray through a pixel, as
    tuples — or None."""
    try:
        o, d = viewport._pixel_to_ray(x, y)
    except Exception:  # noqa: BLE001
        return None
    if o is None or d is None:
        return None
    return (o.x(), o.y(), o.z()), (d.x(), d.y(), d.z())


def ray_distance(viewport, origin, d):
    """Distance along the ray to the nearest VISIBLE face — or None."""
    try:
        return viewport.ray_distance(vec(*origin), vec(*d))
    except Exception:  # noqa: BLE001
        return None


def group_at(viewport, x: float, y: float):
    """The group under the viewport pixel (x, y), or None."""
    try:
        return viewport.pick_group(x, y)
    except Exception:  # noqa: BLE001
        return None


def selecting(viewport) -> bool:
    """The host's Select tool is out (not a drawing tool, not ours)."""
    return type(getattr(viewport, "active_tool", None)).__name__ \
        == "SelectTool"


#: this package's own top name, whatever it is loaded as: «archxq_it» by the
#: dev loader, but «ingetrazo_plugin_<folder>» for a buyer (IngeTrazo's
#: plugin loader) — a check for the literal «archxq_it» never matched there
#: (the catalog maintainer's note on PR #77, 2026-10-13)
PACKAGE = __name__.split(".")[0]


def ours(obj) -> bool:
    """``obj`` (a tool, a widget) is one of this package's classes."""
    return (type(obj).__module__ or "").split(".")[0] == PACKAGE


PLOT_NAME = "ArchXQ Plot"


def terrain_bottom(viewport, doc: dict):
    """The lowest point of the plot's ground as BUILT (its mesh), or None."""
    g = find_plot(viewport, (doc.get("plot") or {}).get("uid"))
    if g is None:
        return None
    try:
        return min(v.z() for f in g.mesh.faces for v in f.vertices)
    except (ValueError, AttributeError):
        return None


def find_plot(viewport, uid: str):
    """The plot group: by uid; else — should a reopened file hand out new
    uids — the one tagged «plot»; else (a plot from before the tag) by
    its name. ArchXQ keeps exactly one."""
    g = find_group(viewport, uid)
    if g is not None:
        return g
    groups = viewport.scene.groups
    return (next((g for g in groups if kind_of(g) == "plot"), None)
            or next((g for g in groups
                     if getattr(g, "name", "") == PLOT_NAME), None))


DIG_COLOR = (0.48, 0.40, 0.31)      # the earth inside a pit
FILL_COLOR = (0.66, 0.60, 0.45)     # earth brought in (a fill, a platform)


def _mesh_group(name: str, faces, soft, color, kind: str, **data):
    """A group from ``terrain.build`` faces: loops of (x, y, z) — or
    {"loop", "holes"} for a face with openings — and the ``soft`` edges
    (pairs of points) drawn smooth."""
    from core.group import Group
    from core.mesh import Mesh
    from PySide6.QtGui import QVector3D

    def v(p):
        return QVector3D(p[0], p[1], p[2])

    mesh = Mesh()
    for f in faces:
        if isinstance(f, dict):
            made = mesh.add_face([v(p) for p in f["loop"]],
                                 [[v(p) for p in h] for h in f["holes"]])
            if f.get("attrs") and made is not None:
                made.attrs.update(f["attrs"])      # (a pit's water)
        else:
            mesh.add_face([v(p) for p in f])
    if soft:
        key = {frozenset((round(a[0], 4), round(a[1], 4), round(a[2], 4))
                         for a in e) for e in soft}
        for e in mesh.edges:
            k = frozenset(((round(e.a.x(), 4), round(e.a.y(), 4),
                            round(e.a.z(), 4)),
                           (round(e.b.x(), 4), round(e.b.y(), 4),
                            round(e.b.z(), 4))))
            if k in key:
                e.soft = True
    _soften_flat_seams(mesh)
    g = Group(mesh, name=name)
    g.material = {"color": color, "opacity": 1.0}
    g.layer = TERRAIN_LAYER
    tag(g, kind, **data)
    return g


def dig_volumes(doc: dict, z0: float = 0.0) -> dict:
    """Earth each excavation takes out (m³), merged ones counted once."""
    from . import terrain
    if not doc.get("plot") or not doc.get("digs"):
        return {}
    return terrain.build(doc, z0, earcut, arrangement)["volumes"]


def _soften_flat_seams(mesh, smooth=(), curved=(), fine=()) -> None:
    """An edge between two faces of ONE plane is no fold — a seam the
    regions left (a pit's floor around a ramp's footprint, a wall cut in
    panels where a ramp meets it): drawn smooth, so it doesn't show. So
    is the joint of two upright panels less than 25° apart (a round
    pit's wall reads as one curve, as SketchUp softens it), and the
    facets of a round tube (``smooth``: their face ids — a handrail's
    eight sides drew eight lines, his screen 2026-10-10). ``curved``: face
    ids of a sweep in any direction: under 25° it reads as one curve there
    too, sloped or not (a corner, a chamfer stay drawn). ``fine``: under
    8° only — a faceted tower roof's curved facets (rooftower: its steps
    up a facet one surface, its hips drawn)."""
    curve = math.cos(math.radians(25))
    nearly = math.cos(math.radians(8))
    tube = math.cos(math.radians(50))
    # each face's normal ONCE (29/11/2026: asked twice per edge, a wall's
    # fine pattern — 160 000 faces, 490 000 edges — spent 11 s here)
    normals = {}

    def normal(f):
        got = normals.get(id(f))
        if got is None:
            n = f.normal
            n = n() if callable(n) else n
            got = normals[id(f)] = (n, n.x(), n.y(), n.z())
        return got
    for e in mesh.edges:
        fs = getattr(e, "faces", None)
        if not fs or len(fs) != 2:
            continue
        f0, f1 = fs[0], fs[1]
        n1, ax, ay, az = normal(f0)
        _n2, bx, by, bz = normal(f1)
        dot = ax * bx + ay * by + az * bz
        if smooth and id(f0) in smooth and id(f1) in smooth \
                and dot >= tube:
            e.soft = True
            continue
        if fine and id(f0) in fine and id(f1) in fine and dot >= nearly:
            e.soft = True
            continue
        if curved and id(f0) in curved and id(f1) in curved \
                and dot >= curve:
            e.soft = True
            continue
        if abs(az) < 0.05 and abs(bz) < 0.05 and dot >= curve \
                and dot < 0.99995:
            e.soft = True                          # a curved wall
            continue
        if dot < 0.99995:
            continue
        # the same plane, not just parallel: a corner of one lies on the other
        p = f1.vertices[0]
        q = f0.vertices[0]
        if abs(n1.dotProduct(p - q, n1)) < 1e-3:
            e.soft = True


def terrain_groups(viewport) -> list:
    """Every group the terrain is made of (the plot, the pits, the
    pavings)."""
    return [g for g in viewport.scene.groups
            if kind_of(g) in ("plot", "dig", "fill", "paving")
            or getattr(g, "name", "") == PLOT_NAME]


PAVE_COLOR = (0.72, 0.72, 0.70)     # a paving before its material is on


def _terrain_made(viewport, doc: dict, z0: float, color) -> tuple:
    """(the new groups, {element id: its group's uid}, the build) of the
    terrain as ``doc`` says — each painted."""
    from . import materials, terrain
    built = terrain.build(doc, z0, earcut, arrangement)
    plot_g = _mesh_group(PLOT_NAME, built["plot"]["faces"],
                         built["plot"]["soft"], color, "plot")
    materials.paint(viewport.scene, plot_g, "plot", "plot", doc)
    new = [plot_g]
    uids = {}
    for d, faces in built["digs"]:
        fill = d.get("kind") == "fill"
        g = _mesh_group(d["name"], faces, built["dig_soft"].get(d["id"], ()),
                        FILL_COLOR if fill else DIG_COLOR,
                        "fill" if fill else "dig", id=d["id"])
        materials.paint(viewport.scene, g, "fill" if fill else "dig",
                        d["id"], doc)
        new.append(g)
        uids[d["id"]] = g.uid
    # the pavings (paving.py): a group each — one hidden under another
    # paving everywhere has no faces, and no group
    for pv, faces in built.get("paves") or ():
        if not faces:
            continue
        g = _mesh_group(pv["name"], faces,
                        (built.get("pave_soft") or {}).get(pv["id"], ()),
                        PAVE_COLOR, "paving", id=pv["id"])
        materials.paint(viewport.scene, g, "paving", pv["id"], doc)
        new.append(g)
        uids[pv["id"]] = g.uid
    return new, uids, built


def terrain_live(viewport, doc: dict, z0: float, color, keep: dict) -> None:
    """The terrain SHOWN as ``doc`` says — no undo step, nothing stored (a
    paving's window, a grip dragged): each terrain group's mesh swapped,
    the one as built kept in ``keep`` {group: mesh} to put back. A paving
    with no group yet is not shown."""
    try:
        new, _u, _b = _terrain_made(viewport, doc, z0, color)
    except Exception:  # noqa: BLE001 — as built, then
        import traceback
        traceback.print_exc()
        return
    by = {}
    for g in new:
        r = _rec(g)
        by[(kind_of(g), r.get("id"))] = g
    for g in terrain_groups(viewport):
        r = _rec(g)
        k = kind_of(g) or "plot"
        m = by.get((k, r.get("id")))
        keep.setdefault(g, g.mesh)
        if m is not None:
            g.mesh = m.mesh
        elif k in ("paving", "dig", "fill"):
            from core.mesh import Mesh
            g.mesh = Mesh()                  # (covered by another now)


def commit_terrain(viewport, key: str, doc: dict, z0: float,
                   color, building=None) -> dict:
    """Rebuild the whole terrain from ``doc`` (its plot and excavations)
    and store ``doc`` — ONE undo step. Returns the stored doc (with the
    new groups' uids). ``building(doc)`` → a ``building_swap`` command,
    run in the same step (slabs that follow an excavation)."""
    from core.history import Command, CompoundCommand, SetPluginDataCommand
    from . import terrain

    ensure_layers(viewport, [TERRAIN_LAYER])
    doc = dict(doc)
    new, uids, built = _terrain_made(viewport, doc, z0, color)
    plot_g = new[0]
    doc["plot"] = dict(doc["plot"], uid=plot_g.uid)
    if doc.get("digs") is not None:
        # every one KEPT — one that can't be built now (outside the plot,
        # its slopes past it) waits, with no group, until it fits again
        doc["digs"] = [dict(d, uid=uids.get(d["id"], ""))
                       for d in doc["digs"]]
    if doc.get("pavings"):
        # (kept too: one off the plot now waits, with no group)
        doc["pavings"] = [dict(p, uid=uids.get(p["id"], ""))
                          for p in doc["pavings"]]
    p = doc["plot"]
    if not (doc.get("view") or {}).get("folds", True):
        show_folds(viewport, plot_g, p["corners"], p["breaks"], False)
    old = terrain_groups(viewport)
    keep_locks(old, new)
    from . import livecut
    plats = livecut.carry_platforms(old, new)   # the host's platforms go along

    class _SwapTerrain(Command):
        def do(self, scene) -> None:
            self._at = {id(g): scene.groups.index(g) for g in old
                        if g in scene.groups}
            for g in old:
                if g in scene.groups:
                    scene.groups.remove(g)
            scene.groups.extend(new)
            _unselect(scene, old)
            self._plats = livecut.hand_over_platforms(scene, plats)

        def undo(self, scene) -> None:
            livecut.give_back_platforms(scene, getattr(self, "_plats", ()))
            for g in new:
                if g in scene.groups:
                    scene.groups.remove(g)
            for g in sorted(old, key=lambda g: self._at.get(id(g), 1e9)):
                if g not in scene.groups:
                    scene.groups.insert(min(self._at.get(id(g),
                                                         len(scene.groups)),
                                            len(scene.groups)), g)
            _unselect(scene, new)

    cmds = [_SwapTerrain()]
    if building is not None:
        cmds.append(building(doc))
    viewport.history.execute(CompoundCommand(
        cmds + [SetPluginDataCommand(key, doc)]))
    viewport.update()
    # one that was built and now can't be (the ground rose under a fill by
    # the border, the plot shrank…): say so — it is kept, not lost
    was = {((getattr(g, "ext", None) or {}).get(EXT_KEY) or {}).get("id")
           for g in old}
    gone = [d["name"] for d in doc.get("digs") or []
            if d["id"] in was and not d.get("uid")]
    if gone:
        from PySide6.QtCore import QTimer
        text = (", ".join(gone) + (" reach" if len(gone) > 1 else " reaches")
                + " past the plot now — kept, but not built until it fits "
                "(steeper edges, or move it in) · Ctrl+Z undoes this")
        # after the caller's own message (this one matters more)
        QTimer.singleShot(60, lambda: flash(viewport, text, 9000))
    return doc


def remove_terrain(viewport, key: str, doc: dict, groups) -> None:
    """Take ``groups`` (terrain ones) out of the model and store ``doc`` —
    ONE undo step (deleting the plot, an excavation without a plot)."""
    from core.history import Command, CompoundCommand, SetPluginDataCommand
    old = [g for g in groups if g in viewport.scene.groups]

    class _Remove(Command):
        def do(self, scene) -> None:
            self._at = {id(g): scene.groups.index(g) for g in old
                        if g in scene.groups}
            for g in old:
                if g in scene.groups:
                    scene.groups.remove(g)

        def undo(self, scene) -> None:
            for g in sorted(old, key=lambda g: self._at.get(id(g), 1e9)):
                if g not in scene.groups:
                    scene.groups.insert(min(self._at.get(id(g),
                                                         len(scene.groups)),
                                            len(scene.groups)), g)

    viewport.history.execute(CompoundCommand(
        [_Remove(), SetPluginDataCommand(key, doc)]))
    viewport.update()


def commit_plot(viewport, key: str, doc: dict, corners, z: float,
                color, thickness: float = 0.0, heights=None,
                closing: int | None = None, breaks=(),
                fresh: bool = False, setbacks: dict | None = None) -> str:
    """Replace the plot group AND store ``doc`` (with the new corners) as
    ONE undo step. Returns the new group's uid. No ``heights`` = flat;
    no ``closing`` = the last side; ``breaks`` = fold lines [[i, j]].
    The setbacks ride along (per-side marks carried across a corner added
    or deleted) unless ``setbacks`` gives new ones or the plot is
    ``fresh`` (a new drawing: no front yet)."""
    n = len(corners)
    hs = [round(float(h), 3) for h in (heights or [0.0] * n)]
    breaks = [sorted(b) for b in breaks]
    from . import plotgeo
    before = doc.get("plot") or {}
    sb = {"sb_dist": dict(before.get("sb_dist") or {})}
    if setbacks is not None:
        sb.update(setbacks)
    elif not fresh and before.get("corners"):
        was = before["corners"]
        f = plotgeo.carry_sides(was, corners, before.get("sb_front") or
                                [False] * len(was), lambda a, b: a or b)
        c = plotgeo.carry_sides(was, corners, before.get("sb_custom") or
                                [None] * len(was))
        r = plotgeo.carry_sides(was, corners, before.get("sb_role") or
                                [None] * len(was))
        if f is not None and c is not None and r is not None:
            sb.update(sb_front=f, sb_custom=c, sb_role=r)
    sb.setdefault("sb_front", [False] * n)
    sb.setdefault("sb_custom", [None] * n)
    sb.setdefault("sb_role", [None] * n)
    doc = dict(doc)
    doc["plot"] = {"corners": [list(p) for p in corners], "uid": "",
                   "thickness": round(float(thickness), 3),
                   "heights": hs,
                   "closing": (n - 1 if closing is None else int(closing) % n),
                   "breaks": breaks, **sb,
                   # the survey is the land's, not the outline's: it stays
                   # through any redraw (points left outside just don't count)
                   "survey": [list(s) for s in before.get("survey") or []],
                   "contour": before.get("contour", 0.5)}
    if fresh:
        doc["digs"] = []             # a new plot: its old pits go with it
    doc = commit_terrain(viewport, key, doc, z, color)
    return doc["plot"]["uid"]


# ---- Walls ---------------------------------------------------------------------------
WALL_COLOR = (0.88, 0.86, 0.82)     # a plain wall: warm light grey


#: what the building is made of — every one rebuilt together
BUILT_KINDS = ("wall", "column", "beam", "slab", "footing", "opening",
               "roof", "ramp", "stair", "guard", "glazing", "street",
               "profile", "copy", "shaped", "pattern", "panel", "drapery",
               "fceiling")
#: a wall's PATTERN (patternwall.py — a group of its own, the WALL's id,
#: 28/11/2026): painted as its wall, never counted as its wall standing
#: (``built_ids``)
PAINTED_AS = {"pattern": "wall"}
KIND_COLOR = {
    "pattern": (0.74, 0.72, 0.68),     # (each face has its own colour)
    "roof": (0.66, 0.36, 0.27),        # tiles (each face has its own)
    "opening": (0.94, 0.94, 0.92),     # frames (each face has its own)
    "wall": WALL_COLOR,
    "column": (0.70, 0.71, 0.72),      # concrete
    "beam": (0.66, 0.67, 0.69),
    "slab": (0.76, 0.77, 0.78),
    "footing": (0.58, 0.58, 0.57),
    "ramp": (0.74, 0.74, 0.73),        # concrete, as the slabs (ramps.py)
    "stair": (0.76, 0.76, 0.75),       # concrete (stairs.py)
    "guard": (0.93, 0.92, 0.88),       # a low wall (guards.py: each part
    #                                    has its own colour)
    "glazing": (0.05, 0.05, 0.06),     # a glass grid (glazing.py: each
    #                                    part has its own colour)
    "street": (0.22, 0.22, 0.23),      # asphalt (streets.py: each part
    #                                    has its own colour)
    "profile": (0.96, 0.96, 0.95),     # a white moulding (along.py: each
    #                                    profile has its own colour)
    "copy": (0.30, 0.31, 0.33),        # copies along a path (copies.py:
    #                                    each object has its own colours)
    "shaped": (0.70, 0.70, 0.68),      # a piece adopted as it is
    #                                    (shaped.py: each face its own look)
    "drapery": (0.80, 0.74, 0.65),     # a curtain (interior.py: each
    #                                    cloth has its own colour)
    "fceiling": (0.93, 0.93, 0.91),    # a feature ceiling (ceilings.py:
    #                                    each part has its own colour)
    "panel": (0.74, 0.72, 0.68),       # a «Pattern panel» (patternface.py:
    #                                    its border; its pattern's own)
}


def _rec(g) -> dict:
    return (getattr(g, "ext", None) or {}).get(EXT_KEY) or {}


def locked(viewport, g) -> bool:
    """IngeTrazo 0.6.0's lock: the group's own, or its layer's."""
    try:
        f = getattr(viewport.scene, "entity_locked", None)
        if callable(f):
            return bool(f(g))
    except Exception:  # noqa: BLE001 — unsure: not locked
        pass
    return bool(getattr(g, "locked", False))


def keep_locks(old, new) -> None:
    """A group made again in place of a LOCKED one stays locked (the same
    element: its kind and id) — the lock is never lost to a rebuild."""
    keys = {(kind_of(g), _rec(g).get("id")) for g in old
            if getattr(g, "locked", False)}
    if keys:
        for g in new:
            if (kind_of(g), _rec(g).get("id")) in keys:
                g.locked = True


def wall_groups(viewport, level_id: str | None = None,
                kinds=("wall",)) -> list:
    """The groups of the walls (or other ``kinds``) — of one level."""
    out = []
    for g in viewport.scene.groups:
        if kind_of(g) not in kinds:
            continue
        if level_id is None or _rec(g).get("level") == level_id:
            out.append(g)
    return out


def ends_dressed(viewport) -> tuple:
    """(the walls that have their group, the ones of them built with the
    finish round their ends — ``building_swap``'s mark)."""
    have, done = set(), set()
    for g in wall_groups(viewport):
        rec = _rec(g)
        have.add(rec.get("id"))
        if rec.get("ends"):
            done.add(rec.get("id"))
    return have, done


def sills_turned(viewport) -> tuple:
    """(the openings that have their group, the ones of them built with
    their outside read off the level — ``building_swap``'s mark)."""
    have, done = set(), set()
    for g in wall_groups(viewport, None, ("opening",)):
        rec = _rec(g)
        have.add(rec.get("id"))
        if rec.get("turned"):
            done.add(rec.get("id"))
    return have, done


def built_ids(viewport) -> set:
    """The ids of every wall / structural element that has its group (a
    pattern's group is no wall: its wall deleted, the wall is gone)."""
    return {_rec(g).get("id") for g in wall_groups(viewport, None,
                                                   BUILT_KINDS)
            if kind_of(g) not in PAINTED_AS}


def outer_loop(pieces) -> list | None:
    """The outer contour of plan pieces put together (the host's
    shapely): the biggest outline, its holes filled."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
    except ImportError:
        return None
    polys = []
    for pc in pieces:
        p = Polygon(pc["outer"], pc["holes"])
        if not p.is_valid:
            p = p.buffer(0)
        polys.append(p)
    u = unary_union(polys).buffer(1e-4, join_style=2).buffer(
        -1e-4, join_style=2)
    if u.is_empty:
        return None
    biggest = max(getattr(u, "geoms", [u]), key=lambda p: p.area)
    coords = list(biggest.exterior.coords)[:-1]
    return Polygon(coords).simplify(1e-4).exterior.coords[:-1]


#: ArchXQ's look at every command the host runs (edits.py): fn(history, cmd)
#: — kept through a reload of this module (two tests reload it: the host's
#: Move was no longer adopted until a restart, found 22/11/2026)
_AFTER_COMMAND = globals().get("_AFTER_COMMAND") or {"fn": None}
#: …and just BEFORE it runs (an Explode of a wall with layers hidden in
#: the 3D: made whole first — layerview.py)
_BEFORE_COMMAND = globals().get("_BEFORE_COMMAND") or {"fn": None}


def watch_commands(fn, before=None) -> None:
    """``fn(history, cmd)`` runs after every command the host's history
    executes (its Move, Rotate, Copy… on ArchXQ's elements are adopted
    there); ``before(history, cmd)`` just before it. The class is wrapped
    once — a new document's history too — and ``fn=None`` takes ArchXQ
    out again (the wrapper stays, idle)."""
    from core.history import History
    _AFTER_COMMAND["fn"] = fn
    _BEFORE_COMMAND["fn"] = before
    if getattr(History.execute, "_axq", False):
        return
    orig = History.execute

    def execute(self, cmd, *a, **kw):
        b = _BEFORE_COMMAND["fn"]
        if b is not None:
            try:
                b(self, cmd)
            except Exception:  # noqa: BLE001 — never break the host's undo
                import traceback
                traceback.print_exc()
        out = orig(self, cmd, *a, **kw)
        f = _AFTER_COMMAND["fn"]
        if f is not None:
            try:
                f(self, cmd)
            except Exception:  # noqa: BLE001 — never break the host's undo
                import traceback
                traceback.print_exc()
        return out
    execute._axq = True
    execute._orig = orig
    History.execute = execute


def group_meshes(group, xf=None, depth: int = 0) -> list:
    """[(mesh, xform or None, group)] of a group AND the groups inside it (a
    component: its own mesh empty, its faces in its children — the wall
    lantern «Farol», his test 10/11/2026), each with the transform that
    takes it to the model (the parent's times its own)."""
    own = getattr(group, "xform", None)
    if xf is None:
        whole = own
    elif own is None:
        whole = xf
    else:
        whole = xf * own
    out = []
    mesh = getattr(group, "mesh", None)
    if mesh is not None:
        out.append((mesh, whole, group))
    if depth < 8:
        for c in list(getattr(group, "children", None) or ()):
            out += group_meshes(c, whole, depth + 1)
    return out


def face_owner(viewport, face, fg):
    """(its top group or None — loose —, its mesh, the transform to the
    model or None, its own group or None) of a face the host picked
    (``pick_face_any``: ``fg`` its group) — None: not found (P3 D6)."""
    sc = viewport.scene
    if fg is not None:
        for g in sc.groups:
            for mesh, xf, sub in group_meshes(g):
                if sub is fg:
                    return g, mesh, xf, sub
        return None
    m = sc.mesh
    if any(face is f for f in m.faces):
        return None, m, None, None
    for g in sc.groups:          # (a group open: its faces come «loose»)
        for mesh, xf, sub in group_meshes(g):
            if any(face is f for f in mesh.faces):
                return g, mesh, xf, sub
    return None


def face_rings(face, xf=None) -> list:
    """A host face's outline and holes, in the model's metres."""
    def pt(v):
        q = getattr(v, "position", v)
        q = xf.map(q) if xf is not None else q
        return (q.x(), q.y(), q.z())
    return [[pt(v) for v in face.vertices]] + [
        [pt(v) for v in h] for h in (face.holes or ()) if len(h) >= 3]


def shared_or_locked(group) -> bool:
    """A component's copy (its faces shared with others) or a locked
    group: its faces are not ours to take (a «Pattern panel» on one keeps
    the face — P3 D6)."""
    if group is None:
        return False
    if getattr(group, "locked", False):
        return True
    for g in [group] + [s for _m, _x, s in group_meshes(group)[1:]]:
        fn = getattr(g, "is_instance", None)
        try:
            if fn() if callable(fn) else fn:
                return True
        except Exception:  # noqa: BLE001 — unsure: kept
            return True
    return False


def drop_faces(viewport, picks) -> None:
    """Take faces of the model out — ``picks`` [(mesh, face, its top group
    or None)] — with their edges left bordering nothing; a group left
    empty goes too. ONE undo step (a «Pattern panel» made in a face's
    place, «Replace the face» — P3 D6): its undo brings back the very
    same faces (the mesh's own snapshot)."""
    from core.history import Command
    items = list(picks)
    meshes: list = []
    for m, _f, _g in items:
        if not any(m is x for x in meshes):
            meshes.append(m)

    class _DropFaces(Command):
        def do(self, scene) -> None:
            self._snaps = [(m, m.capture_state()) for m in meshes]
            self._gone = []
            for m, f, _g in items:
                if not any(f is x for x in m.faces):
                    continue
                edges = [e for e in m.edges
                         if any(x is f for x in e.faces or ())]
                m.remove_face(f)
                for e in edges:
                    if not (e.faces or ()):
                        m.remove_edge(e)
            for m in meshes:
                try:
                    m.prune_orphan_vertices()
                except Exception:  # noqa: BLE001 — leftovers draw nothing
                    pass
            for _m, _f, g in items:
                if g is None or g not in scene.groups \
                        or any(g is x for x, _i in self._gone):
                    continue
                if not any(len(mm.faces) or len(mm.edges)
                           for mm, _x, _s in group_meshes(g)):
                    self._gone.append((g, scene.groups.index(g)))
            for g, _i in self._gone:
                scene.groups.remove(g)

        def undo(self, scene) -> None:
            for g, i in sorted(self._gone, key=lambda t: t[1]):
                if g not in scene.groups:
                    scene.groups.insert(min(i, len(scene.groups)), g)
            for m, snap in self._snaps:
                m.restore_state(snap)

    viewport.history.execute(_DropFaces())
    viewport.update()


def add_loose_faces(viewport, rings_list, color=None) -> list:
    """Faces put in the model, loose — ``rings_list`` [[outline, holes…]
    of (x, y, z)…] — ONE undo step (its undo: the mesh as it was), the new
    ones selected. → the faces (F4 of the ceilings: a level's outline put
    back in the drawing to change)."""
    from core.history import Command
    made: list = []

    class _AddFaces(Command):
        def do(self, scene) -> None:
            m = scene.mesh
            self._snap = m.capture_state()
            made.clear()
            for rings in rings_list:
                f = m.add_face([vec(*p) for p in rings[0]],
                               [[vec(*p) for p in h] for h in rings[1:]]
                               or None)
                if color is not None:
                    f.attrs["color"] = tuple(color)
                made.append(f)

        def undo(self, scene) -> None:
            scene.mesh.restore_state(self._snap)

    viewport.history.execute(_AddFaces())
    sel = viewport.scene.selection
    try:
        sel.clear()
        sel.update(made)
    except Exception:  # noqa: BLE001 — a selection kept as it was
        pass
    viewport.update()
    return list(made)


def join_last_steps(history, first) -> None:
    """The last two undo steps (``first`` and what ArchXQ ran right after
    it) become ONE: Ctrl+Z takes back the host's Move and the rebuild
    that followed it together."""
    from core.history import CompoundCommand
    st = history.undo_stack
    if len(st) < 2 or st[-2] is not first:
        return
    second = st.pop()
    both = CompoundCommand([first, second])
    if hasattr(first, "_history_mesh"):
        both._history_mesh = first._history_mesh
    st[-1] = both


def join_since(history, n0: int) -> None:
    """Every undo step pushed since the stack held ``n0`` becomes ONE: a
    level's height / the ground floor's level stored, then the terrain and
    the walls made again at it — one Ctrl+Z takes them all back. (One
    Ctrl+Z took back only the walls: the model said the new level, the
    view showed the old one — verificação 0.31.0, V4, 01/12/2026.)"""
    from core.history import CompoundCommand
    st = history.undo_stack
    if n0 < 0 or len(st) - n0 < 2:
        return
    steps = list(st[n0:])
    del st[n0:]
    both = CompoundCommand(steps)
    if hasattr(steps[0], "_history_mesh"):
        both._history_mesh = steps[0]._history_mesh
    st.append(both)


def touch_scene(viewport, light: bool = False, preview: bool = True) -> None:
    """The scene's drawing changed outside the undo history (a live
    preview): the host redraws it. ``light``: only redrawn — the version
    goes up, so the host sends the changed group again (its meshes'
    fingerprints), but its «scene changed» signal is not sent: its
    listeners took ~0.45 s on his corporate building at every live step,
    the build itself 0.05 s (18/11/2026). A preview is nothing stored —
    the commit after it signals as ever.
    A light PREVIEW is counted on the scene (``data_version``): the
    document did not change, a reading of it kept for the drag still
    holds. ``preview`` False: groups put back or taken away — a reading
    is made again (``ui._live`` reads which groups are there)."""
    sc = viewport.scene
    try:
        sc.version += 1
        if light and preview:
            sc._axq_previews = getattr(sc, "_axq_previews", 0) + 1
    except (AttributeError, TypeError):
        pass
    if not light and hasattr(viewport, "notify_scene_changed"):
        viewport.notify_scene_changed()
    else:
        viewport.update()


def data_version(scene):
    """The scene's version less ArchXQ's own light previews
    (``touch_scene(light=True)``): it moves when something else changed
    — a commit, an undo, the host's tools — and stays while a bar or a
    grip is dragged (the document read again at every step of a drag:
    ~50 ms on his corporate building, ~400 ms when its foundations were
    worked out again — 09/12/2026). None: the scene has no version.
    Nor does a change of what is only SHOWN — the host's ``bump_view``
    (a click that selects, a Move's preview, an eye in the outliner) moves
    ``version`` and ``view_version`` together: every click threw the
    reading away, ~35–60 ms on his corporate building (tempo real
    18/12/2026). Hidden / shown by ArchXQ still counts: it touches the
    scene as well."""
    v = getattr(scene, "version", None)
    if not isinstance(v, int):
        return None
    view = getattr(scene, "view_version", 0)
    return v - int(getattr(scene, "_axq_previews", 0) or 0) - (
        view if isinstance(view, int) else 0)


def select_ids(viewport, ids: set, kinds=None) -> None:
    """Select ArchXQ's groups of these element ids (after a rebuild) —
    ``kinds``: only those (a wall's pattern alone: («pattern»,)). A wall's
    PATTERN is never selected with its wall (its own piece: clicked)."""
    sel = getattr(viewport.scene, "selection", None)
    if not isinstance(sel, set):
        return
    sel.clear()
    sel.update(g for g in viewport.scene.groups if _rec(g).get("id") in ids
               and (kind_of(g) not in PAINTED_AS if kinds is None
                    else kind_of(g) in kinds))
    touch_scene(viewport)


def _unselect(scene, groups) -> None:
    """Groups taken out of the scene leave the selection too — else their
    outline stayed drawn until the next click (his screen, 2026-10-05)."""
    sel = getattr(scene, "selection", None)
    if isinstance(sel, set):
        sel.difference_update(groups)


def commit_build(viewport, key: str, doc: dict, elevations,
                 level_layer_of, only=None, context=None) -> dict:
    """Rebuild EVERY wall and structural element of the building from
    ``doc`` and store ``doc`` — ONE undo step. (A slab moves the walls
    under it; a wall's ends depend on its neighbours: the whole building
    is made again together.) One group per element, on its level's layer,
    tagged with its kind. ``only``: just these elements' (fastcommit.py —
    nothing else is built from them), the rest left as it is; ``context``:
    built besides them for their joints alone, never swapped."""
    from core.history import CompoundCommand, SetPluginDataCommand
    viewport.history.execute(CompoundCommand(
        [building_swap(viewport, doc, elevations, level_layer_of, only,
                       context),
         SetPluginDataCommand(key, doc)]))
    viewport.update()
    return doc


def commit_some(viewport, key: str, doc: dict, elevations, level_layer_of,
                ids) -> dict:
    """``commit_build`` for elements nothing else depends on (a low wall,
    a glass grid): ONLY their groups are made again — the rest of the
    building stays as it is — and ``doc`` is stored: ONE undo step. (The
    whole building took ~0.7 s on his test file at every chip and bar —
    his test, 2026-10-15.) ``ids``: the elements changed, added or gone."""
    from core.group import Group
    from core.history import Command, CompoundCommand, SetPluginDataCommand

    from . import edits
    from . import materials
    from . import structure as S
    ids = set(ids)
    recs = {e["id"]: e for e in doc.get("structure") or []
            if e["id"] in ids}
    made = S.elements_live(doc, elevations, set(recs)) if recs else {}
    layers = {lv["id"]: level_layer_of(lv["name"]) for lv in doc["levels"]}
    ensure_layers(viewport, list(layers.values()))
    new = []
    for eid, faces in made.items():
        e = recs[eid]
        if not faces or e["level"] not in layers:
            continue
        g = Group(mesh_of(faces), name=e["name"])
        g.material = {"color": KIND_COLOR.get(e["type"], WALL_COLOR),
                      "opacity": 1.0}
        g.layer = layers[e["level"]]
        tag(g, e["type"], id=eid, level=e["level"])
        edits.stamp(g, 0)
        materials.paint(viewport.scene, g, e["type"], eid, doc)
        new.append(g)
    old = [g for g in viewport.scene.groups
           if kind_of(g) in BUILT_KINDS and _rec(g).get("id") in ids]
    # (a copy the host made — a low wall pasted —: as in ``building_swap``)
    old += stray_copies([g for g in viewport.scene.groups
                         if kind_of(g) in BUILT_KINDS
                         and _rec(g).get("id") not in ids])
    keep_locks(old, new)

    from . import livecut
    cuts = livecut.carry(old, new)       # the host's live booleans go along

    class _SwapSome(Command):
        def do(self, scene) -> None:
            self._at = {id(g): scene.groups.index(g) for g in old
                        if g in scene.groups}
            for g in old:
                if g in scene.groups:
                    scene.groups.remove(g)
            scene.groups.extend(new)
            _unselect(scene, old)
            self._cuts = livecut.hand_over(scene, cuts)

        def undo(self, scene) -> None:
            livecut.give_back(scene, getattr(self, "_cuts", ()))
            for g in new:
                if g in scene.groups:
                    scene.groups.remove(g)
            for g in sorted(old, key=lambda g: self._at.get(id(g), 1e9)):
                if g not in scene.groups:
                    scene.groups.insert(min(self._at.get(id(g),
                                                         len(scene.groups)),
                                            len(scene.groups)), g)
            _unselect(scene, new)

    viewport.history.execute(CompoundCommand(
        [_SwapSome(), SetPluginDataCommand(key, doc)]))
    viewport.update()
    return doc


def whole_meshes(viewport, doc: dict, elevations, groups) -> list:
    """[(group, its element built WHOLE)] for the groups of walls / slabs
    with layers hidden in the 3D (layerview.py, his OK 02/11): an Explode
    and a sheet's view see them whole. Painted as built."""
    from . import layerview as LV
    from . import materials
    from . import structure as S
    if not doc.get("hidden_layers"):
        return []
    els = {e["id"]: ("wall", e) for e in doc.get("walls") or ()}
    els.update({e["id"]: ("slab", e) for e in doc.get("structure") or ()
                if e.get("type") == "slab"})
    want = []
    for g in groups:
        r = _rec(g)
        k, el = els.get(r.get("id"), (None, None))
        if el is not None and kind_of(g) == k \
                and LV.hidden_of(doc, k, el):
            want.append((g, r))
    if not want:
        return []
    built = S.build(LV.show_all(doc), elevations,
                    only={r["id"] for _g, r in want})
    out = []
    for g, r in want:
        e = next((e for e in built if e["id"] == r["id"]
                  and e["kind"] == kind_of(g)
                  and e.get("floor") == r.get("floor")), None)
        if e is None:
            continue
        m = mesh_of(e["faces"])
        whole = type(g)(m, name=g.name)
        if e.get("floor"):
            materials.paint(viewport.scene, whole, "floor", e["floor"], doc)
        else:
            materials.paint(viewport.scene, whole, e["kind"], e["id"], doc)
        out.append((g, whole.mesh))
    return out


def _put_edges(mesh, pending) -> None:
    """A piece adopted as it is: its edges drawn soft / hidden again — each
    found on ITS face by the nearest corners (a key rounded to 0.1 mm
    missed the ones on a rounding's edge: 8 of a vase's 192, live 13/11)."""
    if not pending:
        return

    def xyz(v):
        v = getattr(v, "position", v)
        return (v.x(), v.y(), v.z())
    by = {frozenset((xyz(e.v0), xyz(e.v1))): e for e in mesh.edges}
    for face, efs in pending:
        ring = [xyz(v) for v in face.vertices] + [
            xyz(v) for h in (getattr(face, "holes", None) or ()) for v in h]

        def near(p):
            best = min(ring, key=lambda r: (r[0] - p[0]) ** 2
                       + (r[1] - p[1]) ** 2 + (r[2] - p[2]) ** 2)
            d = sum((best[i] - p[i]) ** 2 for i in range(3))
            return best if d < 1e-8 else None      # (0.1 mm)
        for p, q, fl in efs:
            a, b = near(p), near(q)
            e = by.get(frozenset((a, b))) if a and b and a != b else None
            if e is None:
                continue
            e.soft = "s" in fl
            e.hidden = "h" in fl
            if "c" in fl:
                e.curve = True


#: (m) how near two points are welded into one vertex by the host's
#: ``Mesh.add_face`` — measured 18/11/2026: 1e-4 apart one vertex, 1.01e-4
#: two (by distance, not by a grid)
WELD = 1e-4


def _welds(pts) -> bool:
    """Has this ring two neighbours the host welds (``WELD``)? Quick: the
    first coordinate apart answers for nearly every pair."""
    w = WELD + 1e-9
    n = len(pts)
    for i in range(n):
        p, q = pts[i - 1], pts[i]
        if abs(p[0] - q[0]) <= w and abs(p[1] - q[1]) <= w \
                and abs(p[2] - q[2]) <= w \
                and sum((p[j] - q[j]) ** 2 for j in range(3)) <= w * w:
            return True
    return False


def welds_in(faces) -> bool:
    """Has any face (or hole) of these a pair ``clean_loop`` takes out?"""
    for f in faces:
        if isinstance(f, dict):
            if _welds(f["loop"]) or any(_welds(h) for h in
                                        f.get("holes") or ()):
                return True
        elif _welds(f):
            return True
    return False


def clean_loop(pts) -> list:
    """A face's ring without the points the host would weld into the one
    before it (and the last into the first). Such a pair is ONE vertex
    twice in the host's face, and its triangulation then went outside the
    face: «ghost» triangles over a stepped top's notches (his screen,
    18/11/2026 — a lap-sided wall with a stepped Shape, its top cut by
    ``walls.topped`` into pieces whose union left points 1e-12 apart). The
    same vertices as the host's: nothing moves."""
    if not _welds(pts):
        return list(pts)
    lim = (WELD + 1e-9) ** 2
    out = []
    for p in pts:
        if out and sum((p[i] - out[-1][i]) ** 2 for i in range(3)) <= lim:
            continue
        out.append(p)
    while len(out) > 1 and sum((out[0][i] - out[-1][i]) ** 2
                               for i in range(3)) <= lim:
        out.pop()
    return out


def mesh_of(faces, hide=()):
    """A host mesh from ArchXQ's faces (plain loops, or {loop, holes,
    color} dicts). ``hide``: edges (``seams.edge_key``) not drawn — a
    wall's joints with its neighbours. Set HERE, on the new mesh: the
    host draws a mesh's edges once (an edge hidden later still showed,
    tried live 2026-10-25)."""
    from core.mesh import Mesh
    from PySide6.QtGui import QVector3D
    mesh = Mesh()
    smooth = set()                     # a round tube's facets (railings)
    curved = set()                     # a sweep's sides, in any direction
    fine = set()                       # a faceted tower's facets (rooftower)
    cloth = {}                         # a curtain's folds (drapery.py): face
    #                                    → its piece (a blind's cells)
    veil = set()                       # …of a cloth seen through
    # a piece adopted as it is (shaped.py): every face's look and drawn
    # edges put back EXACTLY — no seam softened of ArchXQ's own
    exact = bool(faces) and all(isinstance(f, dict) and "ef" in f
                                for f in faces)
    pending = []                       # (host face, its edges drawn otherwise)
    for f in faces:
        if isinstance(f, dict):
            if exact:                  # (as adopted: its edges by index)
                loop, holes = f["loop"], f["holes"]
            else:
                loop = clean_loop(f["loop"])
                holes = [h for h in (clean_loop(h) for h in f["holes"])
                         if len(h) >= 3]
                if len(loop) < 3:
                    continue
            face = mesh.add_face([QVector3D(*q) for q in loop],
                                 [[QVector3D(*q) for q in h]
                                  for h in holes])
            if f.get("soft") and face is not None:
                smooth.add(id(face))
            if f.get("curve") and face is not None:
                curved.add(id(face))
            if f.get("fine") and face is not None:
                fine.add(id(face))
            if f.get("cloth") and face is not None:
                cloth[id(face)] = f["cloth"]
                if f.get("veil"):
                    veil.add(id(face))
            if f.get("color") is not None and face is not None:
                # glass, leaf… — the host wants RGB in "color" and the
                # alpha apart in "opacity" (the glTF/Blender export
                # unpacks exactly three values)
                c = tuple(f["color"])
                face.attrs["color"] = c[:3]
                if len(c) > 3 and c[3] < 1.0:
                    face.attrs["opacity"] = c[3]
            if f.get("attrs") and face is not None:
                for k, v in f["attrs"].items():
                    face.attrs[k] = (tuple(v[:3]) if k == "color" else
                                     dict(v) if isinstance(v, dict) else v)
            if exact and f["ef"] and face is not None:
                pending.append((face, f["ef"]))
        else:
            loop = clean_loop(f)
            if len(loop) >= 3:
                mesh.add_face([QVector3D(*q) for q in loop])
    if exact:
        _put_edges(mesh, pending)
        return mesh
    _soften_flat_seams(mesh, smooth, curved, fine)
    if cloth:
        # a fold is never a line, however tight — and a cloth seen through
        # shows none at all (black lines over it read as bars)
        for e in mesh.edges:
            fs = getattr(e, "faces", None) or ()
            if len(fs) == 2 and all(id(f) in cloth for f in fs):
                if cloth[id(fs[0])] != cloth[id(fs[1])]:
                    continue           # (from a cell to the next: a line)
                e.soft = True
            if veil and any(id(f) in veil for f in fs):
                e.hidden = True
    if hide:
        from .seams import edge_key
        for e in mesh.edges:
            a, b = e.v0.position, e.v1.position
            if edge_key((a.x(), a.y(), a.z()), (b.x(), b.y(), b.z())) in hide:
                # hidden, not soft: a soft edge would blend the top's
                # shading into the joint's
                e.hidden = True
    return mesh


def _mesh_points(mesh) -> list:
    return [(v.x(), v.y(), v.z()) for f in getattr(mesh, "faces", ())
            for v in f.vertices]


def _plain_face_boxes(viewport) -> list:
    """The boxes of the plain faces of the model — loose, or in groups of
    his own (an ArchXQ wall put in one of his groups, Peter's #140): the
    sides of an exploded wall's holes (explode.freed)."""
    from . import explode as X
    out = []

    def add(mesh, xf):
        for f in getattr(mesh, "faces", ()):
            pts = [xf.map(v) if xf is not None else v for v in f.vertices]
            out.append(X.box_of((p.x(), p.y(), p.z()) for p in pts))
    add(viewport.scene.mesh, None)
    for g in viewport.scene.groups:
        if kind_of(g) is not None:
            continue
        for mesh, xf, sub in group_meshes(g):
            if sub is g or kind_of(sub) is None:
                add(mesh, xf)
    return out


def _freed_frames(viewport, doc: dict, old: list, new: list,
                  kept: set) -> list:
    """The door / window groups of ``old`` whose wall was EXPLODED in the
    host (explode.py) — and their curtains: their record gone, no wall of
    ours at them, the loose mesh at them. Left as plain groups, never
    taken away."""
    from . import explode as X
    ops = {o.get("id") for o in doc.get("openings") or []}
    # (a window's curtain too — it hangs on it: plain with it, 21/12/2026)
    els = {e.get("id") for e in doc.get("structure") or []}
    frames = {id(g): X.box_of(_mesh_points(g.mesh)) for g in old
              if getattr(g, "xform", None) is None and (
                  (kind_of(g) == "opening" and _rec(g).get("id") not in ops)
                  or (kind_of(g) == "drapery"
                      and _rec(g).get("id") not in els))}
    if not frames:
        return []
    walls = [X.box_of(_mesh_points(g.mesh))
             for g in wall_groups(viewport, None, ("wall",))
             if id(g) in kept] + [X.box_of(_mesh_points(g.mesh))
                                  for g in new if kind_of(g) == "wall"]
    free = X.freed(frames, walls, _mesh_points(viewport.scene.mesh),
                   _plain_face_boxes(viewport))
    # a door is several groups (frame, leaf, glass): one free, all free
    eids = {_rec(g).get("id") for g in old if id(g) in free}
    return [g for g in old if id(g) in frames and _rec(g).get("id") in eids]


def stray_copies(groups) -> list:
    """The host's copies among ``groups``: moved from where they were built
    while another group of the same element and part still stands there
    (one moved with no twin in place is the element itself: left)."""
    from . import edits
    same: dict = {}
    for g in groups:
        r = _rec(g)
        if r.get("id"):
            same.setdefault((kind_of(g), r["id"], r.get("k", 0),
                             r.get("floor")), []).append(g)
    out = []
    for gs in same.values():
        if len(gs) < 2:
            continue
        try:
            away = [g for g in gs if edits.motion(g) is not None]
        except Exception:  # noqa: BLE001 — unsure: all left
            continue
        if len(away) < len(gs):
            out += away
    return out


def build_sig(e: dict, layer, look: str, k: int, hide) -> str:
    """A built element's fingerprint: one the same as a scene group's
    leaves that group in place (``building_swap``). ``look``: what its
    painting reads (materials.look_key) — its type's look included."""
    import hashlib
    return hashlib.blake2b(repr((
        e["faces"], e["name"], e["kind"], e["id"], e["level"],
        layer, bool(e.get("inwall")), e.get("okind"),
        k, look, e.get("floor"),
        sorted(sorted(p) for p in hide) if hide else None)
        # (a piece adopted: its category — its IFC class, its «Show» chip)
        + ((e["cat"],) if e.get("cat") else ())
        # (points the host welds taken out of its faces: ``clean_loop``,
        # 18/11/2026 — one built before kept its «ghost» triangles, its
        # sig the same: this one mark has it built once again)
        + (("w",) if welds_in(e["faces"]) else ())).encode(),
        digest_size=16).hexdigest()


def wall_boxes(viewport) -> dict:
    """{wall id: (lo, hi)} — where each ArchXQ wall stands in the scene now
    (its groups' faces, in the world): fastcommit.openings_near finds the
    walls touching one from them. A wall moved in the host and not yet
    read back is left out (unsure of it: the whole level then)."""
    return element_boxes(viewport, ("wall",))


def element_boxes(viewport, kinds=None) -> dict:
    """{element id: (lo, hi)} — ``wall_boxes`` for elements of ``kinds``
    (None: every kind but the plot's, the ground's): where each stands in
    the scene, all its groups. One moved in the host and not yet read back
    is left out (unsure of it)."""
    from . import edits
    out: dict = {}
    groups = (wall_groups(viewport, None, kinds) if kinds is not None
              else [g for g in viewport.scene.groups if kind_of(g)
                    and kind_of(g) not in ("plot", "terrain", "ground")])
    for g in groups:
        wid = _rec(g).get("id")
        vs = getattr(g.mesh, "vertices", None)
        if not wid or not vs:
            continue
        try:
            if edits.motion(g) is not None:
                out[wid] = None
                continue
        except Exception:  # noqa: BLE001 — unsure of it
            out[wid] = None
            continue
        xf = g.xform
        ps = [v.position if xf is None else xf.map(v.position) for v in vs]
        lo = (min(p.x() for p in ps), min(p.y() for p in ps),
              min(p.z() for p in ps))
        hi = (max(p.x() for p in ps), max(p.y() for p in ps),
              max(p.z() for p in ps))
        if wid in out:
            if out[wid] is None:
                continue
            (l0, h0) = out[wid]
            lo = tuple(min(x, y) for x, y in zip(lo, l0))
            hi = tuple(max(x, y) for x, y in zip(hi, h0))
        out[wid] = (lo, hi)
    return {k: v for k, v in out.items() if v is not None}


def building_swap(viewport, doc: dict, elevations, level_layer_of,
                  only=None, context=None):
    """The command that puts the building rebuilt from ``doc`` in place of
    the one in the scene (not executed: ``commit_build`` runs it — and the
    terrain's commit, when the slabs follow an excavation). ``only``: a set
    of ids — just their pieces built (``structure.build``'s ``only``: the
    rest read as context, exactly as a whole build reads it) and swapped;
    every other group stays in place, untouched (fastcommit.py).
    ``context`` (with ``only``): walls built too, ONLY for the joints of
    the ones in ``only`` (seams.hidden_edges reads a wall's neighbours'
    faces) — never swapped nor taken away (fastcommit.openings_near)."""
    from core.group import Group
    from core.history import Command
    from core.mesh import Mesh
    from PySide6.QtGui import QVector3D

    from . import edits
    from . import materials
    from . import structure as S

    layers = {lv["id"]: level_layer_of(lv["name"]) for lv in doc["levels"]}
    ensure_layers(viewport, list(layers.values()))
    # ONLY what changed is swapped (his recording, 2026-10-19: the full
    # building — 394 groups — was replaced at every edit, the undo history
    # keeping every old copy: ~80 MB an edit, until IngeTrazo hung). A group
    # built from the same faces, name, layer, tags and materials as one in
    # the scene stays as it is.
    # Its materials: only what ITS painting reads (materials.look_key) —
    # the whole table made every group «changed» at any material change:
    # 402 groups rebuilt, 2.3 s (his test, 01/11). Its TYPE is in it: types
    # A, B and C with the same layers — a wall switched from C to A was
    # kept, still wearing C's look (his test, 01/11). (A neighbour's look
    # reaches a wall through its joints: ``hide`` below.)
    looks: dict = {}

    def look_of(e):
        pk = ("floor", e["floor"]) if e.get("floor") else (
            PAINTED_AS.get(e["kind"], e["kind"]), e["id"])
        if pk not in looks:
            looks[pk] = materials.look_key(doc, *pk)
        return looks[pk]
    only = set(only) if only is not None else None
    ctx = set(context or ()) - (only or set()) if only is not None \
        else set()

    def mine(g) -> bool:              # (``only``: its groups alone)
        return only is None or _rec(g).get("id") in only
    have: dict = {}
    for g in wall_groups(viewport, None, BUILT_KINDS):
        if not mine(g):
            continue
        sig = _rec(g).get("sig")
        if sig is None:
            continue
        try:                       # moved / turned in the host: built anew
            if edits.motion(g) is not None:
                continue
        except Exception:  # noqa: BLE001 — unsure: built anew
            continue
        have.setdefault(sig, []).append(g)
    kept = set()
    new = []
    nth: dict = {}               # the groups of one element: 0, 1…
    built = S.build(doc, elevations,
                    only=only if not ctx else only | ctx)
    # the walls' joints drawn clean (seams.py; Cesar's ticket, 2026-10-25)
    try:
        from .seams import hidden_edges
        joints = hidden_edges(built, lambda el, color:
                              materials.wall_face_mat(doc, el, color),
                              {w["id"] for w in doc.get("walls") or []
                               if w.get("kind") in ("arc", "circle")})
    except Exception:  # noqa: BLE001 — the lines drawn, as before
        joints = {}
    for i, e in enumerate(built):
        k = nth[e["id"]] = nth.get(e["id"], -1) + 1
        if e["id"] in ctx:
            continue                 # (read for the joints: left as it is)
        hide = joints.get(i, ())
        sig = build_sig(e, layers.get(e["level"]), look_of(e), k, hide)
        same = have.get(sig)
        ends = e["kind"] == "wall" and any(
            isinstance(f, dict) and f.get("wrapped") for f in e["faces"])
        if same:
            g = same.pop()
            kept.add(id(g))                   # unchanged: left in place
            if ends and not _rec(g).get("ends"):   # (it is so already)
                g.ext = dict(g.ext or {}, **{EXT_KEY: dict(_rec(g),
                                                           ends=1)})
            if e.get("turned") and not _rec(g).get("turned"):
                g.ext = dict(g.ext or {}, **{EXT_KEY: dict(_rec(g),
                                                           turned=1)})
            continue
        g = Group(mesh_of(e["faces"], hide), name=e["name"])
        if e["kind"] != "shaped":
            # (a piece adopted as it is: none of its own — a face without a
            # look shows as it did, the host's colour, front and back)
            g.material = {"color": KIND_COLOR[e["kind"]], "opacity": 1.0}
        g.layer = layers[e["level"]]
        extra = {}
        if e.get("inwall"):              # hidden inside a wall (see ui)
            extra["inwall"] = True
        if e.get("okind"):               # door | window
            extra["okind"] = e["okind"]
        if e.get("floor"):               # a room's floor on a layered slab
            extra["floor"] = e["floor"]
        if ends:                         # the finish round its ends
            extra["ends"] = 1
        if e.get("turned"):              # its outside read off the level
            extra["turned"] = 1
        if e.get("cat"):                 # a piece adopted (shaped.py)
            extra["cat"] = e["cat"]
        # (its build's fingerprint: kept in its tag — saved with the file)
        tag(g, e["kind"], id=e["id"], level=e["level"], sig=sig, **extra)
        # where it was built: the host's Move / Rotate / Copy is read from
        # it (edits.py)
        edits.stamp(g, k)
        if e.get("floor"):
            materials.paint(viewport.scene, g, "floor", e["floor"], doc)
        else:
            materials.paint(viewport.scene, g,
                            PAINTED_AS.get(e["kind"], e["kind"]), e["id"],
                            doc)
        new.append(g)
    old = [g for g in wall_groups(viewport, None, BUILT_KINDS)
           if id(g) not in kept and mine(g)]
    if only is not None:
        # a copy the host made (pasted, Move + Ctrl) wears its original's
        # id: its own element is built new, the copy itself goes — else the
        # two stood one on the other until the next whole build (22/12/2026)
        old += stray_copies([g for g in wall_groups(viewport, None,
                                                    BUILT_KINDS)
                             if id(g) not in kept and not mine(g)])
    keep_locks(old, new)
    # the doors / windows of a wall EXPLODED in the host stay, as plain
    # groups (explode.py) — taken out of ``old``, their tag dropped
    try:
        free = _freed_frames(viewport, doc, old, new, kept)
    except Exception:  # noqa: BLE001 — unsure: they go with their wall
        free = []
    old = [g for g in old if not any(g is f for f in free)]
    from . import livecut
    cuts = livecut.carry(old, new)       # the host's live booleans go along

    class _SwapWalls(Command):
        def do(self, scene) -> None:
            self._at = {id(g): scene.groups.index(g) for g in old
                        if g in scene.groups}
            for g in old:
                if g in scene.groups:
                    scene.groups.remove(g)
            scene.groups.extend(new)
            _unselect(scene, old)
            self._ext = [(g, g.ext) for g in free]
            for g in free:
                g.ext = {k: v for k, v in (g.ext or {}).items()
                         if k != EXT_KEY}
            self._cuts = livecut.hand_over(scene, cuts)

        def undo(self, scene) -> None:
            livecut.give_back(scene, getattr(self, "_cuts", ()))
            for g, ext in getattr(self, "_ext", ()):
                g.ext = ext
            for g in new:
                if g in scene.groups:
                    scene.groups.remove(g)
            for g in sorted(old, key=lambda g: self._at.get(id(g), 1e9)):
                if g not in scene.groups:
                    scene.groups.insert(min(self._at.get(id(g),
                                                         len(scene.groups)),
                                            len(scene.groups)), g)
            _unselect(scene, new)

    return _SwapWalls()


# ---- Camera / view ---------------------------------------------------------------
def standard_view(viewport, name: str) -> None:
    """top | front | right | back | left | iso — keeps the projection."""
    cam = viewport.camera
    persp = cam.perspective
    cam.set_view(name)
    cam.perspective = persp
    viewport.update()


#: the camera looks straight down when its pitch is this close to 90° —
#: tight: the host's orbit stops at ~89° (1.553 rad), and ANY orbit out
#: of the plan must read as leaving it
TOP_PITCH_TOL = 0.005        # rad (~0.3°)


def camera_state(viewport) -> dict:
    """Where the camera is: enough to put it back exactly."""
    from PySide6.QtGui import QVector3D
    cam = viewport.camera
    return {"target": QVector3D(cam.target), "yaw": float(cam.yaw),
            "pitch": float(cam.pitch), "distance": float(cam.distance),
            "perspective": bool(cam.perspective)}


def set_camera_state(viewport, s: dict) -> None:
    from PySide6.QtGui import QVector3D
    cam = viewport.camera
    cam.target = QVector3D(s["target"])
    cam.yaw, cam.pitch = s["yaw"], s["pitch"]
    cam.distance = s["distance"]
    cam.perspective = s["perspective"]
    viewport.update()


def is_top(s: dict) -> bool:
    """Looking straight down (any turn about the vertical)."""
    return s["pitch"] >= math.pi / 2 - TOP_PITCH_TOL


def plan_camera(viewport) -> None:
    """The plan: from the top, parallel, over what is looked at now."""
    cam = viewport.camera
    cam.set_view("top")
    cam.perspective = False
    viewport.update()


#: what the 3D view showed before the plan — kept ON that view: each project
#: tab has its own (one note for all: a tab's plan left with the other's note
#: gone stayed in hidden line, without the axes — his test, 06/11)
_STYLE_WAS = "_axq_style_was"


def plan_style(viewport, on: bool, mode: str = "hidden_line") -> None:
    """The plan seen in HIDDEN LINE (his call, 2026-10-02 — compared with
    the host's «técnico» and Monochrome: the walls read best white on the
    background): the file's own style, face mode «hidden_line», as the 3D
    view's ``style_override`` — a VIEW change only: the document's style,
    the undo and «unsaved» are not touched. Off: what was there before."""
    import dataclasses
    if on:
        keep_style_in_renders()
        if not hasattr(viewport, _STYLE_WAS):
            setattr(viewport, _STYLE_WAS,
                    getattr(viewport, "style_override", None))
        base = getattr(viewport.scene, "display_style", None)
        if base is not None:
            # «hidden_line» (the plan) or «xray» (see-through: the X-ray
            # button of the plan / elevations, 2026-10-10)
            viewport.style_override = dataclasses.replace(base,
                                                          face_mode=mode)
    elif hasattr(viewport, _STYLE_WAS):
        viewport.style_override = getattr(viewport, _STYLE_WAS)
        delattr(viewport, _STYLE_WAS)
    viewport.update()


def keep_style_in_renders() -> None:
    """The host's sheet pictures (the composer, the sheet tabs' thumbnails)
    draw each frame WITH the live 3D view and, done, set its
    ``style_override`` to None instead of putting it back: the plan's
    hidden line gone — textures shown, the Plan button still on (his test,
    19/11/2026: a reference's opacity changed in the level's window, the
    scene changed, the thumbnails drawn again). Wrapped once, per class:
    the view's own style (and the host's ``plano_style``) put back after
    each frame, only when the host left it empty."""
    try:
        from views import composer as C
    except Exception:  # noqa: BLE001 — another host: nothing to keep
        return
    for name in ("ComposerWindow", "SceneThumbnailer"):
        cls = getattr(C, name, None)
        orig = getattr(cls, "render_frame", None) if cls else None
        if orig is None or "_axq_render_orig" in vars(cls):
            continue

        def render_frame(self, *a, _orig=orig, **k):
            vp = getattr(getattr(self, "_window", None), "viewport", None)
            keep = {n: getattr(vp, n, None)
                    for n in ("style_override", "plano_style")} \
                if vp is not None else {}
            try:
                return _orig(self, *a, **k)
            finally:
                for n, v in keep.items():
                    if v is not None and getattr(vp, n, None) is None:
                        try:
                            setattr(vp, n, v)
                        except Exception:  # noqa: BLE001
                            pass
                # the frame drew the plan's cut WITH the live view, its
                # other levels' layers left out — and 0.6.4.1 kept the click
                # index it made for it: back in 3D only that level's groups
                # could be clicked (his test, 29/11/2026: a Level 1 wall on
                # screen, Basement 2's sheet tab — its thumbnail at the
                # opening, again at every Plan view)
                if vp is not None:
                    fresh_picks(vp)
        cls._axq_render_orig = orig
        cls.render_frame = render_frame


def release_style_in_renders() -> None:
    """The host's own ``render_frame`` back (the extension switched off)."""
    try:
        from views import composer as C
    except Exception:  # noqa: BLE001
        return
    for name in ("ComposerWindow", "SceneThumbnailer"):
        cls = getattr(C, name, None)
        if cls is not None and "_axq_render_orig" in vars(cls):
            cls.render_frame = vars(cls)["_axq_render_orig"]
            delattr(cls, "_axq_render_orig")


_ORBITS = ("orbit", "orbit_about")


def lock_orbit(viewport, on: bool) -> None:
    """The plan is LOCKED to the top (his call, 2026-10-02): the mouse's
    orbit (``camera.orbit`` / ``orbit_about``, called by the 3D view's
    mouse-move) does nothing while it lasts — pan and zoom stay free."""
    cam = viewport.camera
    for name in _ORBITS:
        if on:
            setattr(cam, name, lambda *_a, **_k: None)
        elif name in getattr(cam, "__dict__", {}):
            delattr(cam, name)              # the class's own again


def fit_plan(viewport, points) -> None:
    """Frame these (x, y) points in the view (the plan over the plot)."""
    from PySide6.QtGui import QVector3D
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    viewport.camera.fit_box(QVector3D(min(xs), min(ys), 0.0),
                            QVector3D(max(xs), max(ys), 0.0))
    viewport.update()


def set_perspective(viewport, on: bool) -> None:
    viewport.camera.perspective = bool(on)
    viewport.update()


def is_perspective(viewport) -> bool:
    return bool(viewport.camera.perspective)


def zoom_extents(viewport) -> None:
    fn = getattr(viewport.window(), "_on_zoom_extents", None)
    if callable(fn):
        fn()


GRID_STEPS = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0)


def grid_step(viewport) -> float | None:
    """The plan grid's fine step on screen now (never under 14 px), or
    None out of a plan (a top, parallel view)."""
    import math
    try:
        if not is_top(camera_state(viewport)) or is_perspective(viewport):
            return None
        cam = viewport.camera
        tx, ty = float(cam.target.x()), float(cam.target.y())
        o = to_pixel(viewport, tx, ty, 0.0)
        e = to_pixel(viewport, tx + 1.0, ty, 0.0)
        if not o or not e:
            return None
        ppm = math.dist(o, e)
        return next((s for s in GRID_STEPS if s * ppm >= 14), GRID_STEPS[-1])
    except Exception:  # noqa: BLE001
        return None


def log_error(where: str) -> None:
    """The current exception's traceback, appended to ArchXQ's own log
    (next to the extension: …/ArchXQ_IT/archxq_errors.log)."""
    import datetime
    import traceback
    from pathlib import Path
    try:
        path = Path(__file__).resolve().parent.parent / "archxq_errors.log"
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] "
                    f"{where}\n{traceback.format_exc()}")
    except Exception:  # noqa: BLE001 — a log that can't be written
        pass


def document_path(window) -> str:
    """The open document's file ("" when it was never saved)."""
    return str(getattr(window, "_current_path", None) or "")


def frames_for_textures(viewport, left: int = 6, ms: int = 60) -> None:
    """A few more frames while the host still has textures to load: it
    loads ``_TEX_PER_FRAME`` (2) a frame and asks for no next one — a
    street (asphalt, concrete, pavers: 3) stayed unseen, only its outline
    selected, until the camera moved (his test, 2026-10-28)."""
    def again():
        try:
            viewport.update()
            # (its flag is the LAST frame's: the first two always go on)
            if left > 1 and (left > 4 or getattr(viewport, "_tex_deferred",
                                                 False)):
                frames_for_textures(viewport, left - 1, ms)
        except RuntimeError:            # the viewport gone (the app closed)
            pass
    QTimer.singleShot(ms, again)


#: the last message on the status bar: [how many so far, when it runs out]
#: — a tool's step hint, wiped by another one (plottools._show_hint), comes
#: back when that one has run out (the host falls back to «… Esc cancels»)
_FLASH = [0, 0.0]


def flash_state() -> tuple:
    return _FLASH[0], _FLASH[1]


def flash(viewport, text: str, ms: int = 4000) -> None:
    import time
    _FLASH[0] += 1
    _FLASH[1] = time.monotonic() + ms / 1000.0
    try:
        from .i18n import tr_parts      # (the host's status bar: not ours)
        text = tr_parts(text)
    except Exception:  # noqa: BLE001
        pass
    try:
        viewport.flash_status(text, ms)
    except Exception:  # noqa: BLE001 — status text is cosmetic
        pass
