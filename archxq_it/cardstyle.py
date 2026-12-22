# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LIBRARY'S CARDS, BLUEPRINT (PLANO_ICONES.md etapa 2 — his ask and
his colours, 10/12/2026): each card a gradient of its FAMILY's colour (the
material or the system, the same in every tab — glass is blue on a door, a
window and a roof alike) and its drawing in white, see-through, over it.

The drawing is the card's own (``library.PICS``), drawn by a painter that
turns every colour into white: a line stays a line (nearly opaque), a face
becomes a see-through white whose strength follows how light it was — the
light top of a box stays lighter than its dark side, the 3D reads as before.

``family(key)`` → a FAMILY name; ``card_picture(key, fam=None)`` → QIcon
(wide, 3 : 2: cardwide.W × H), kept once made.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QIcon, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap)

#: the families: (dark, light) — his sheet of 10/12/2026, made more vivid
#: at his ask («é importante ele ficar com as cores bem vivas»)
FAMILIES = {
    "masonry": ("#a4482a", "#e3845a"),      # 1 a simple wall, brick
    "us": ("#8f5a1e", "#d89c50"),           # 2 American layers (wood)
    "eu": ("#30547c", "#6d9dcc"),           # 3 European layers
    "concrete": ("#46525e", "#8e9eae"),     # 4 concrete, the structure
    "glass": ("#11618d", "#3eaadc"),        # 5 glass
    "door": ("#723a16", "#bb763c"),         # 6 a door with no glass, wood
    "roof": ("#9a2e20", "#dc624a"),         # 7 a tiled roof
    "metal": ("#465560", "#9aabb8"),        # 8 metal
    "stairs": ("#3c7c37", "#86c47b"),       # 9 stairs and ramps
    "ground": ("#6b7e18", "#b8cc4c"),       # 10 the ground, outdoors
    "drawing": ("#2c3a48", "#62778c"),      # 11 profiles and patterns
    "yours": ("#5a3cc4", "#a48cf2"),        # 12 what he made
    # the windows, all glass, one colour per group — all blue was
    # monotonous (his screen, 11/12/2026: «muita cor azul nas janelas»)
    "win_hinged": ("#0b6b5f", "#33b89e"),   # teal
    "win_other": ("#2c3f9c", "#6d88e8"),    # indigo
    "win_fixed": ("#9a6410", "#e4b048"),    # gold (a steel blue looked
    #                                         the sliding ones' blue)
    "win_shapes": ("#8c2a5c", "#d86aa0"),   # rose
    "fabric": ("#8a2f86", "#d683cf"),       # orchid: curtains (16/12)
    "blind": ("#0f6f7c", "#48c0c8"),        # turquoise: blinds
    # Interior ▸ Ceilings (20/12/2026): a colour per group
    "ceil_classic": ("#8a5a14", "#e2b04a"),   # gold
    "ceil_modern": ("#1d5fa8", "#62a2ec"),    # sky blue
    "ceil_wood": ("#7a3f18", "#c47a3e"),      # wood
    "ceil_geo": ("#6b2f9a", "#b27ae6"),       # violet
}

_CEIL_GROUPS = {"Classic": "ceil_classic", "Modern": "ceil_modern",
                "Wood & panel": "ceil_wood", "Geometric": "ceil_geo"}


def _ceil_family(key: str) -> str:
    try:
        from .ceilings import BY_KEY
        return _CEIL_GROUPS.get(BY_KEY[key[5:]][0], "ceil_classic")
    except Exception:  # noqa: BLE001 — the tool's card, or unknown
        return "ceil_wood"

#: a window's group (favourites.CATS «window») → its colour; «Sliding»
#: keeps the glass blue
_WIN_GROUPS = {"Hinged": "win_hinged", "Others that open": "win_other",
               "Fixed": "win_fixed", "Shapes": "win_shapes"}


def _win_family(key: str) -> str:
    try:
        from .favourites import CATS
        for name, keys in CATS.get("window", ()):
            if key[4:] in keys:
                return _WIN_GROUPS.get(name, "glass")
    except Exception:  # noqa: BLE001 — blue, then
        pass
    return "glass"

#: a door or a window with glass in it: blue, the others wood
_GLASS_DOORS = ("door_glass", "door_shop", "door_half", "door_french",
                "door_french2", "door_transom", "door_side_right",
                "door_side_both", "door_side_both_top",
                "door_side_double", "door_side_panelled")
_METAL_DOORS = ("door_garage", "door_rollup", "door_tilt")


def family(key: str, tab: str | None = None) -> str:
    """The family of the card ``key`` (``tab``: its library tab, when the
    key says nothing)."""
    k = key or ""
    if k.startswith("win_"):
        return _win_family(k)
    if k.startswith("ceil_"):
        return _ceil_family(k)
    if k.startswith("drape_"):
        return "blind" if k[6:] in (
            "roller", "dual", "roman", "venetian", "alu", "honeycomb",
            "vertical", "panel", "shutters") else "fabric"
    if k in _GLASS_DOORS or k.startswith("glaz_"):
        return "glass"
    if k in _METAL_DOORS:
        return "metal"
    if k.startswith("door_"):
        return "door"
    if k.startswith(("mk_", "rk_", "fk_")):
        mid = k[3:]
        if mid.startswith(("us", "rus", "fus")):
            return "us"
        if mid.startswith(("eu", "reu", "feu", "uk", "ruk", "fuk")):
            return "eu"
        return "roof" if k.startswith("rk_") else "concrete"
    if k.startswith("wall_grid_"):
        return ("masonry" if k.endswith(("vent", "jali")) else "glass")
    if k == "wall_curtain":
        return "glass"
    if k == "wall_look_concrete":
        return "concrete"
    if k.startswith(("wall_", "void_")) or k in ("guard_wall",
                                                 "guard_boundary"):
        return "masonry"
    if k in ("guard_glass", "canopy_glass"):
        return "glass"
    if k in ("guard_steel", "guard_wallrail", "canopy_metal"):
        return "metal"
    if k in ("canopy_slats", "slab_timber", "slab_pergola"):
        return "us"
    if k.startswith(("roof_",)):
        return "roof"
    if k.startswith(("stair_", "ramp_")):
        return "stairs"
    if k.startswith(("pave_", "grid_")) or k == "street":
        return "ground"
    if k.startswith(("profile_", "pat_")):
        return "drawing"
    if k.startswith("copy_"):
        return "yours"
    if k.startswith(("col_", "beam_", "slab_", "raised_", "canopy_")):
        return "concrete"
    return {"wall": "masonry", "door": "door", "window": "glass",
            "roof": "roof", "stair": "stairs", "pattern": "drawing",
            "profile": "drawing", "copy": "yours", "pave": "ground",
            }.get(tab or "", "concrete")


# ---- the white painter -------------------------------------------------------
def _light(c: QColor) -> float:
    """0..1: how light a colour looks."""
    return (0.299 * c.redF() + 0.587 * c.greenF() + 0.114 * c.blueF())


def _white_face(c: QColor) -> QColor:
    """A face's colour → see-through white: a light face stronger (the top
    of a box), a dark one fainter (its side)."""
    a = c.alphaF()
    return QColor(255, 255, 255, int(255 * a * (0.16 + 0.50 * _light(c))))


def _white_line(c: QColor) -> QColor:
    return QColor(255, 255, 255, int(255 * c.alphaF() * 0.92))


def _brush_colour(b: QBrush) -> QColor:
    g = b.gradient()
    if g is not None and g.stops():
        cs = [s[1] for s in g.stops()]
        r = sum(c.redF() for c in cs) / len(cs)
        gg = sum(c.greenF() for c in cs) / len(cs)
        bb = sum(c.blueF() for c in cs) / len(cs)
        aa = sum(c.alphaF() for c in cs) / len(cs)
        return QColor.fromRgbF(r, gg, bb, aa)
    return b.color()


def _white_pixmap(pm: QPixmap) -> QPixmap:
    """``pm`` in white: each pixel's alpha from how light it was."""
    try:
        import numpy as np
        from PySide6.QtGui import QImage
        img = pm.toImage().convertToFormat(QImage.Format_ARGB32)
        w, h = img.width(), img.height()
        a = np.frombuffer(img.constBits(), np.uint8,
                          count=img.sizeInBytes()).reshape(
            h, img.bytesPerLine())[:, :w * 4].reshape(h, w, 4)
        b, g, r, al = (a[:, :, i].astype(np.float32) for i in range(4))
        lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
        out = np.empty((h, w, 4), np.uint8)
        out[:, :, :3] = 255
        out[:, :, 3] = np.clip(al * (0.22 + 0.62 * lum), 0, 255).astype(
            np.uint8)
        q = QImage(out.tobytes(), w, h, w * 4, QImage.Format_ARGB32).copy()
        res = QPixmap.fromImage(q)
        res.setDevicePixelRatio(pm.devicePixelRatio())
        return res
    except Exception:  # noqa: BLE001 — as it is
        return pm


class WhitePainter(QPainter):
    """A QPainter that draws every colour in white (the blueprint): the
    card drawings call setPen / setBrush / fillRect on it as on any."""

    def setPen(self, pen):  # noqa: N802 — Qt's name
        if isinstance(pen, QPen):
            if pen.style() == Qt.NoPen:
                return super().setPen(pen)
            q = QPen(pen)
            q.setColor(_white_line(_brush_colour(pen.brush())))
            q.setBrush(QBrush(_white_line(_brush_colour(pen.brush()))))
            return super().setPen(q)
        if isinstance(pen, (QColor, Qt.GlobalColor, str)):
            return super().setPen(_white_line(QColor(pen)))
        return super().setPen(pen)

    def setBrush(self, brush):  # noqa: N802
        if isinstance(brush, QBrush):
            if brush.style() == Qt.NoBrush:
                return super().setBrush(brush)
            return super().setBrush(QBrush(_white_face(_brush_colour(brush))))
        if isinstance(brush, (QColor, Qt.GlobalColor, str)):
            return super().setBrush(QBrush(_white_face(QColor(brush))))
        return super().setBrush(brush)

    def fillRect(self, *args):  # noqa: N802
        args = list(args)
        last = args[-1]
        if isinstance(last, QBrush):
            args[-1] = QBrush(_white_face(_brush_colour(last)))
        elif isinstance(last, (QColor, Qt.GlobalColor, str)):
            args[-1] = _white_face(QColor(last))
        return super().fillRect(*args)

    #: a paving's texture IS what tells it apart: kept a photo
    keep_photos = False

    def drawPixmap(self, *args):  # noqa: N802
        """A picture on a card (an object's drawing, a paving's texture):
        made white like the rest (its light parts the strongest); a
        paving's photo kept, a little faint."""
        args = list(args)
        i = next((j for j, a in enumerate(args) if isinstance(a, QPixmap)),
                 None)
        if i is None:
            return super().drawPixmap(*args)
        if self.keep_photos:
            o = self.opacity()
            self.setOpacity(o * 0.85)
            try:
                return super().drawPixmap(*args)
            finally:
                self.setOpacity(o)
        args[i] = _white_pixmap(args[i])
        return super().drawPixmap(*args)


# ---- the card -----------------------------------------------------------------
#: the drawing's margin inside the coloured tile (logical px)
PAD = 7
_cache: dict = {}


def background(p: QPainter, w: float, h: float, fam: str) -> None:
    """The family's gradient, dark at the foot and the left, light at the
    head and the right, its corners round."""
    dark, light = FAMILIES.get(fam, FAMILIES["concrete"])
    g = QLinearGradient(QPointF(0, h), QPointF(w, 0))
    g.setColorAt(0.0, QColor(dark))
    g.setColorAt(1.0, QColor(light))
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, w, h), 7, 7)
    p.fillPath(path, QBrush(g))


def card_picture(key: str, fam: str | None = None,
                 tab: str | None = None) -> QIcon:
    """The card ``key`` blueprint: its family's gradient and its drawing
    (``library.PICS[key]``) in white, fitted wide (cardwide)."""
    fam = fam or family(key, tab)
    ck = (key, fam)
    if ck in _cache:
        return _cache[ck]
    from . import cardwide as CW
    from . import library as LB
    W, H, DPR = CW.W, CW.H, CW.DPR
    pm = QPixmap(W * DPR, H * DPR)
    pm.setDevicePixelRatio(DPR)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    background(p, W, H, fam)
    p.end()
    from . import cardiso as CI
    draw = CI.ISO.get(key)
    if draw is not None:              # drawn in 3D: measured as drawn
        from PySide6.QtGui import QImage
        probe = QImage(LB.PX * 2, LB.PX * 2,
                       QImage.Format_ARGB32_Premultiplied)
        probe.fill(Qt.transparent)
        q = QPainter(probe)
        q.scale(2, 2)
        try:
            draw(q)
        finally:
            q.end()
        box, r = CW._ink_box(probe), 2.0
    else:
        draw = LB.PICS.get(key)
        box = r = None
        if draw is not None:
            src = LB.picture(key).pixmap(LB.QSize(LB.PX, LB.PX))
            box = CW._ink_box(src.toImage())
            r = src.devicePixelRatio() or 1.0
    if draw is not None:
        if box is not None:
            s, dx, dy = fit(box, 1.0 / r, W, H)
            p = WhitePainter(pm)
            p.keep_photos = key.startswith("pave_")
            p.setRenderHint(QPainter.Antialiasing)
            p.translate(dx, dy)
            p.scale(s, s)
            try:
                draw(p)
            except Exception:  # noqa: BLE001 — the tile alone
                pass
            finally:
                p.end()
    _cache[ck] = QIcon(pm)
    return _cache[ck]


def fit(box, k, W, H):
    """(scale, dx, dy) fitting ``box`` (× ``k``) inside the tile, PAD
    round it, growing at most cardwide.GROW."""
    from . import cardwide as CW
    x0, y0, x1, y1 = (v * k for v in box)
    bw, bh = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
    s = min((W - 2 * PAD) / bw, (H - 2 * PAD) / bh, CW.GROW)
    return s, (W - bw * s) / 2 - x0 * s, (H - bh * s) / 2 - y0 * s


def card_of(icon: QIcon, key, fam: str = "yours") -> QIcon:
    """A square picture with no drawing behind it (a type of his, a
    photo): on its family's tile, as it is."""
    if key in _cache:
        return _cache[key]
    from . import cardwide as CW
    from PySide6.QtCore import QSize
    W, H, DPR = CW.W, CW.H, CW.DPR
    pm = QPixmap(W * DPR, H * DPR)
    pm.setDevicePixelRatio(DPR)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    background(p, W, H, fam)
    src = _white_pixmap(icon.pixmap(QSize(192, 192)))
    box = CW._ink_box(src.toImage())
    if box is not None:
        r = src.devicePixelRatio() or 1.0
        s, dx, dy = fit(box, 1.0 / r, W, H)
        bx = [v / r for v in box]
        p.drawPixmap(QRectF(bx[0] * s + dx, bx[1] * s + dy,
                            (bx[2] - bx[0]) * s, (bx[3] - bx[1]) * s),
                     src, QRectF(box[0], box[1], box[2] - box[0],
                                 box[3] - box[1]))
    p.end()
    _cache[key] = QIcon(pm)
    return _cache[key]


def clear() -> None:
    _cache.clear()
