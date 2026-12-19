# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tool icons for the left strip.

IngeTrazo draws its own icons (views.icons) — reusing them keeps ArchXQ
looking like part of the program. The few ArchXQ needs that the host has
no picture for are drawn here in the same spirit: a plain picture of what
the tool does, light ink with the host's orange accent.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

INK = QColor("#d6d9dd")
ACCENT = QColor("#e8742c")
PX = 64


def _canvas():
    pm = QPixmap(PX, PX)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    return pm, p


def _pen(color=INK, w=4.0, dash=False) -> QPen:
    pen = QPen(color, w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    if dash:
        pen.setStyle(Qt.DashLine)
    return pen


def _dot(p, x, y, r=5.0, color=ACCENT) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(x, y), r, r)


def _survey(p) -> None:
    """Scattered survey points, one of them marked."""
    for x, y in ((14, 44), (26, 20), (40, 36), (52, 16), (50, 50),
                 (22, 54)):
        _dot(p, x, y, 4.0, INK)
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(40, 26), QPointF(40, 46))
    p.drawLine(QPointF(30, 36), QPointF(50, 36))


def _add_point(p) -> None:
    """An edge with a new point on it (+)."""
    p.setPen(_pen())
    p.drawLine(QPointF(8, 48), QPointF(56, 48))
    _dot(p, 8, 48, 4.0, INK)
    _dot(p, 56, 48, 4.0, INK)
    _dot(p, 32, 48, 6.0)
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(32, 10), QPointF(32, 32))
    p.drawLine(QPointF(21, 21), QPointF(43, 21))


def _fit(p) -> None:
    """A dashed plot around a small building."""
    p.setPen(_pen(INK, 3.5, dash=True))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(8, 8, 48, 48))
    p.setPen(_pen(ACCENT, 4))
    p.drawRect(QRectF(22, 24, 20, 18))
    p.drawLine(QPointF(20, 26), QPointF(32, 16))
    p.drawLine(QPointF(32, 16), QPointF(44, 26))


def _excavate(p) -> None:
    """Ground line with a stepped pit below it."""
    p.setPen(_pen())
    p.drawLine(QPointF(4, 22), QPointF(18, 22))
    p.drawLine(QPointF(46, 22), QPointF(60, 22))
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(18, 22), QPointF(24, 48))
    p.drawLine(QPointF(24, 48), QPointF(40, 48))
    p.drawLine(QPointF(40, 48), QPointF(46, 22))


def _eye_shape(p, color) -> None:
    from PySide6.QtGui import QPainterPath
    path = QPainterPath()
    path.moveTo(6, 32)
    path.quadTo(32, 6, 58, 32)
    path.quadTo(32, 58, 6, 32)
    p.setPen(_pen(color, 4))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


def _eye(p) -> None:
    """Shown: an open eye."""
    _eye_shape(p, INK)
    _dot(p, 32, 32, 8.0, INK)


def _eye_off(p) -> None:
    """Hidden: a dim eye, struck through."""
    dim = QColor(INK)
    dim.setAlpha(110)
    _eye_shape(p, dim)
    p.setPen(_pen(dim, 4))
    p.drawLine(QPointF(12, 52), QPointF(52, 12))


def _eye_part(p) -> None:
    """Partly shown (some parts of the level switched off): the eye dim,
    its pupil an open ring."""
    dim = QColor(INK)
    dim.setAlpha(110)
    _eye_shape(p, dim)
    p.setPen(_pen(INK, 4))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(32, 32), 7.0, 7.0)


def _edit(p) -> None:
    """A pencil: open the thing's own window."""
    p.setPen(_pen(INK, 4))
    p.drawLine(QPointF(16, 48), QPointF(46, 18))
    p.drawLine(QPointF(24, 56), QPointF(54, 26))
    p.drawLine(QPointF(46, 18), QPointF(54, 26))
    p.drawLine(QPointF(16, 48), QPointF(12, 60))
    p.drawLine(QPointF(24, 56), QPointF(12, 60))


def _ramp(p) -> None:
    """Ground line, a ramp going down into a pit."""
    p.setPen(_pen())
    p.drawLine(QPointF(4, 20), QPointF(20, 20))
    p.drawLine(QPointF(50, 46), QPointF(60, 46))
    p.drawLine(QPointF(50, 46), QPointF(50, 20))
    p.drawLine(QPointF(50, 20), QPointF(60, 20))
    p.setPen(_pen(ACCENT, 4.5))
    p.drawLine(QPointF(20, 20), QPointF(50, 46))
    p.setPen(_pen(ACCENT, 3))
    p.drawLine(QPointF(30, 46), QPointF(40, 46))      # the arrow: down
    p.drawLine(QPointF(40, 46), QPointF(36, 41))


def _stair(p) -> None:
    """A flight of steps going up, its floor line under it."""
    p.setPen(_pen())
    p.drawLine(QPointF(4, 54), QPointF(60, 54))
    p.setPen(_pen(ACCENT, 4.5))
    pts = [(8, 54), (8, 44), (20, 44), (20, 34), (32, 34), (32, 24),
           (44, 24), (44, 14), (56, 14)]
    for a, b in zip(pts, pts[1:]):
        p.drawLine(QPointF(*a), QPointF(*b))


def _sq(p, x, y, s=10.0, color=ACCENT) -> None:
    """A column's section: a filled square centred on (x, y)."""
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawRect(QRectF(x - s / 2, y - s / 2, s, s))


def _col_single(p) -> None:
    """One column (a square), its axes dashed."""
    p.setPen(_pen(INK, 2.5, dash=True))
    p.drawLine(QPointF(8, 32), QPointF(56, 32))
    p.drawLine(QPointF(32, 8), QPointF(32, 56))
    _sq(p, 32, 32, 18)


def _col_row(p) -> None:
    """Columns in a row."""
    p.setPen(_pen(INK, 2.5, dash=True))
    p.drawLine(QPointF(4, 32), QPointF(60, 32))
    for x in (12, 32, 52):
        _sq(p, x, 32, 12)


def _col_grid(p) -> None:
    """A grid of columns."""
    p.setPen(_pen(INK, 2.0, dash=True))
    for v in (12, 32, 52):
        p.drawLine(QPointF(v, 4), QPointF(v, 60))
        p.drawLine(QPointF(4, v), QPointF(60, v))
    for x in (12, 32, 52):
        for y in (12, 32, 52):
            _sq(p, x, y, 9)


def _col_corners(p) -> None:
    """Walls (an L and a T), a column where they meet."""
    p.setPen(_pen(INK, 5))
    p.drawLine(QPointF(10, 54), QPointF(10, 10))
    p.drawLine(QPointF(10, 10), QPointF(56, 10))
    p.drawLine(QPointF(36, 10), QPointF(36, 54))
    _sq(p, 10, 10, 12)
    _sq(p, 36, 10, 12)


def _beam_walls(p) -> None:
    """A wall (outline) with a beam along its top (orange band)."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(10, 26, 44, 30))
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(6, 14, 52, 11))


def _slab_walls(p) -> None:
    """Walls round a room (outline), the slab filling it."""
    p.setPen(Qt.NoPen)
    c = QColor(ACCENT)
    c.setAlpha(150)
    p.setBrush(c)
    p.drawRect(QRectF(8, 8, 48, 48))
    p.setPen(_pen(INK, 4.5))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(8, 8, 48, 48))
    p.drawLine(QPointF(32, 8), QPointF(32, 34))


def _slab_hole(p) -> None:
    """A slab (filled) with an opening through it (dashed)."""
    c = QColor(INK)
    c.setAlpha(120)
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    path_rect = QRectF(6, 10, 52, 44)
    p.drawRect(path_rect)
    p.setBrush(QColor(0, 0, 0, 0))
    p.setCompositionMode(QPainter.CompositionMode_Clear)
    p.drawRect(QRectF(26, 22, 22, 20))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setPen(_pen(ACCENT, 3.5, dash=True))
    p.drawRect(QRectF(26, 22, 22, 20))


#: an OPENING's ink (the slab bar's «Opening» mode): the AI badge's green
HOLE_INK = QColor("#5fd38a")


def _green_host(p, key: str) -> None:
    """The HOST's own icon for ``key`` with its light ink turned GREEN (the
    orange stays) — an opening's shape: the very picture of the slab's, as
    sharp, in another colour (his ask, 2026-11-11: the same icon confused;
    a picture of our own, a cut-out slab, was blurred at the bar's size)."""
    from PySide6.QtGui import QImage
    try:
        from views.icons import tool_icon
        img = tool_icon(key).pixmap(QSize(PX, PX)).toImage()
    except Exception:  # noqa: BLE001 — no host picture: nothing drawn
        return
    img = img.convertToFormat(QImage.Format_ARGB32)
    g = HOLE_INK
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() and c.hsvSaturation() < 70:     # the grey ink
                img.setPixelColor(x, y, QColor(g.red(), g.green(), g.blue(),
                                               c.alpha()))
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(QRectF(0, 0, PX, PX), img)


def _hole_rect(p) -> None:
    _green_host(p, "rectangle")


def _hole_rect_c(p) -> None:
    _green_host(p, "rectangle_center")


def _hole_rect_r(p) -> None:
    _green_host(p, "rotated_rect")


def _hole_chain(p) -> None:
    _green_host(p, "geopath")


def _hole_circle(p) -> None:
    _green_host(p, "circle")


def _roof_walls(p) -> None:
    """A house's walls (outline) with a gable roof over them."""
    from PySide6.QtGui import QPolygonF
    c = QColor(ACCENT)
    c.setAlpha(170)
    p.setPen(_pen(ACCENT, 3.5))
    p.setBrush(c)
    p.drawPolygon(QPolygonF([QPointF(4, 32), QPointF(32, 8),
                             QPointF(60, 32)]))
    p.setPen(_pen(INK, 4.5))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(12, 32, 40, 24))


def _sheet_plain(p) -> None:
    """A landscape sheet with its title block. (Was «_sheet», the same name
    as the level's guide sheet further down, which replaced it: the
    Sheets bar's «Make» / «Open» icons failed — found 01/12/2026.)"""
    p.setPen(_pen(INK, 3.5))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(4, 12, 56, 40))
    p.drawLine(QPointF(36, 44), QPointF(60, 44))
    p.drawLine(QPointF(36, 44), QPointF(36, 52))


def _doc_sheets(p) -> None:
    """A sheet with a plan on it: make the drawings and sheets."""
    _sheet_plain(p)
    p.setPen(_pen(ACCENT, 3.5))
    p.drawRect(QRectF(12, 18, 18, 20))
    p.drawLine(QPointF(21, 18), QPointF(21, 28))


def _io(p) -> None:
    """A folder with an arrow in and an arrow out: import / export."""
    from PySide6.QtGui import QPolygonF
    p.setPen(_pen(INK, 4))
    p.setBrush(Qt.NoBrush)
    p.drawPolygon(QPolygonF([QPointF(4, 18), QPointF(22, 18), QPointF(28, 24),
                             QPointF(60, 24), QPointF(60, 56),
                             QPointF(4, 56)]))
    p.setPen(_pen(ACCENT, 4.5))
    p.drawLine(QPointF(20, 34), QPointF(20, 50))       # in: down
    p.drawLine(QPointF(14, 44), QPointF(20, 50))
    p.drawLine(QPointF(26, 44), QPointF(20, 50))
    p.drawLine(QPointF(44, 50), QPointF(44, 34))       # out: up
    p.drawLine(QPointF(38, 40), QPointF(44, 34))
    p.drawLine(QPointF(50, 40), QPointF(44, 34))


def _grid_snap(p) -> None:
    """A grid with a magnet dot on a crossing: snap to the grid."""
    p.setPen(_pen(INK, 3))
    for k in (12, 32, 52):
        p.drawLine(QPointF(k, 6), QPointF(k, 58))
        p.drawLine(QPointF(6, k), QPointF(58, k))
    _dot(p, 32, 32, 8.0)


def _web(p) -> None:
    """A globe: the ArchXQ page."""
    p.setPen(_pen(INK, 4))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(32, 32), 24, 24)
    p.drawEllipse(QPointF(32, 32), 10, 24)
    p.drawLine(QPointF(8, 32), QPointF(56, 32))
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(13, 20), QPointF(51, 20))
    p.drawLine(QPointF(13, 44), QPointF(51, 44))


def _sparkles(p) -> None:
    """Sparkles, in a 64 px square: the picture people now read as «AI»."""
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ff8a3d"))
    for x, y, r in ((27, 35, 25), (51, 13, 11), (53, 52, 7)):
        k = r * 0.14                # how far the sides pull in to the middle
        star = QPainterPath(QPointF(x, y - r))
        for ex, ey, sx, sy in ((x + r, y, 1, -1), (x, y + r, 1, 1),
                               (x - r, y, -1, 1), (x, y - r, -1, -1)):
            star.quadTo(QPointF(x + sx * k, y + sy * k), QPointF(ex, ey))
        p.drawPath(star)


def _doc_dxf(p) -> None:
    """A page with a drawn corner (lines) and an arrow down: export DXF."""
    from PySide6.QtGui import QPolygonF
    p.setPen(_pen(INK, 3.5))
    p.setBrush(Qt.NoBrush)
    p.drawPolygon(QPolygonF([QPointF(14, 4), QPointF(40, 4), QPointF(50, 14),
                             QPointF(50, 60), QPointF(14, 60)]))
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(20, 16), QPointF(20, 30))
    p.drawLine(QPointF(20, 30), QPointF(34, 30))
    p.setPen(_pen(ACCENT, 4.5))
    p.drawLine(QPointF(32, 36), QPointF(32, 54))
    p.drawLine(QPointF(25, 47), QPointF(32, 54))
    p.drawLine(QPointF(39, 47), QPointF(32, 54))


def _doc_rooms(p) -> None:
    """A plan cut into rooms, one named (a label line in it)."""
    p.setPen(_pen(INK, 4))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(6, 8, 52, 48))
    p.drawLine(QPointF(32, 8), QPointF(32, 56))
    p.drawLine(QPointF(32, 32), QPointF(58, 32))
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(12, 28), QPointF(26, 28))
    p.drawLine(QPointF(14, 36), QPointF(24, 36))


def _doc_open(p) -> None:
    """A sheet with an arrow out of it: open the sheets."""
    _sheet_plain(p)
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(14, 38), QPointF(30, 22))
    p.drawLine(QPointF(20, 22), QPointF(30, 22))
    p.drawLine(QPointF(30, 22), QPointF(30, 32))


def _doc_pdf(p) -> None:
    """A page with its corner folded and an arrow down: export a PDF."""
    from PySide6.QtGui import QPolygonF
    p.setPen(_pen(INK, 3.5))
    p.setBrush(Qt.NoBrush)
    p.drawPolygon(QPolygonF([QPointF(14, 4), QPointF(40, 4), QPointF(50, 14),
                             QPointF(50, 60), QPointF(14, 60)]))
    p.setPen(_pen(ACCENT, 4.5))
    p.drawLine(QPointF(32, 20), QPointF(32, 48))
    p.drawLine(QPointF(23, 39), QPointF(32, 48))
    p.drawLine(QPointF(41, 39), QPointF(32, 48))


def _op_door(p) -> None:
    """A door in plan: the wall's two stubs, the leaf open, its swing."""
    p.setPen(_pen(INK, 6))
    p.drawLine(QPointF(4, 48), QPointF(16, 48))
    p.drawLine(QPointF(52, 48), QPointF(60, 48))
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(16, 48), QPointF(16, 12))
    p.setPen(_pen(ACCENT, 2.5, dash=True))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(-20, 12, 72, 72), 0 * 16, 90 * 16)


def _op_window(p) -> None:
    """A window in plan: the wall's stubs, the frame, the glass."""
    p.setPen(_pen(INK, 6))
    p.drawLine(QPointF(4, 32), QPointF(14, 32))
    p.drawLine(QPointF(50, 32), QPointF(60, 32))
    p.setPen(_pen(ACCENT, 3))
    p.drawLine(QPointF(14, 24), QPointF(14, 40))
    p.drawLine(QPointF(50, 24), QPointF(50, 40))
    p.drawLine(QPointF(14, 29), QPointF(50, 29))
    p.drawLine(QPointF(14, 35), QPointF(50, 35))


def _op_void(p) -> None:
    """A void: the wall cut, nothing in it (a dashed span)."""
    p.setPen(_pen(INK, 6))
    p.drawLine(QPointF(4, 32), QPointF(16, 32))
    p.drawLine(QPointF(48, 32), QPointF(60, 32))
    p.setPen(_pen(ACCENT, 3, dash=True))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(16, 22, 32, 20))


def _foot_pads(p) -> None:
    """A column standing on a wider pad (section)."""
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawRect(QRectF(26, 6, 12, 34))
    p.setBrush(ACCENT)
    p.drawRect(QRectF(10, 40, 44, 14))


def _foot_strips(p) -> None:
    """A wall standing on a strip footing (section)."""
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawRect(QRectF(27, 6, 10, 34))
    p.setBrush(ACCENT)
    p.drawRect(QRectF(16, 40, 32, 12))
    p.setPen(_pen(INK, 2.5, dash=True))
    p.drawLine(QPointF(4, 58), QPointF(60, 58))


def _foot_pad(p) -> None:
    """A pad drawn by hand (plan): the pad, its column, the click on it."""
    p.setPen(_pen(ACCENT, 4))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(10, 10, 44, 44))
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawRect(QRectF(26, 26, 12, 12))
    p.setPen(_pen(INK, 2.5))
    p.drawLine(QPointF(32, 2), QPointF(32, 20))
    p.drawLine(QPointF(32, 44), QPointF(32, 62))


def _foot_strip(p) -> None:
    """A strip drawn point by point (plan): a band turning a corner, its
    clicks marked."""
    from PySide6.QtGui import QPolygonF
    run = QPolygonF([QPointF(8, 54), QPointF(8, 14), QPointF(54, 14)])
    p.setPen(_pen(ACCENT, 10))
    p.setBrush(Qt.NoBrush)
    p.drawPolyline(run)
    p.setPen(_pen(INK, 2.5))
    p.drawPolyline(run)
    for x, y in ((8, 54), (8, 14), (54, 14)):
        _dot(p, x, y, 4.5, INK)


def _foot_path(p) -> None:
    """Footings along a path (plan): pads on its points, joined by a strip
    turning a corner — no column over them."""
    from PySide6.QtGui import QPolygonF
    run = QPolygonF([QPointF(10, 54), QPointF(10, 12), QPointF(54, 12)])
    p.setPen(_pen(ACCENT, 7))
    p.setBrush(Qt.NoBrush)
    p.drawPolyline(run)
    p.setPen(_pen(INK, 2.0, dash=True))
    p.drawPolyline(run)
    p.setPen(_pen(INK, 2.5))
    p.setBrush(ACCENT)
    for x, y in ((10, 54), (10, 33), (10, 12), (32, 12), (54, 12)):
        p.drawRect(QRectF(x - 6, y - 6, 12, 12))


def _ghost(p) -> None:
    """The ghost level, OFF: two floors in thin dim outline."""
    dim = QColor(INK)
    dim.setAlpha(80)
    p.setPen(_pen(dim, 3.5))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(20, 8, 36, 30))
    p.drawRect(QRectF(8, 26, 36, 30))


def _ghost_on(p) -> None:
    """The ghost level, ON: the floor behind FILLED in its light blue, the
    front one bold — unmistakable next to the dim «off» (his eye,
    2026-10-06: two thin squares changing colour hardly showed)."""
    blue = QColor("#6fa8dc")
    p.setPen(Qt.NoPen)
    p.setBrush(blue)
    p.drawRect(QRectF(18, 6, 40, 34))
    p.setPen(_pen(INK, 5))
    p.setBrush(QColor(INK).darker(400))
    p.drawRect(QRectF(8, 26, 36, 30))


def _sheet(p, on: bool) -> None:
    """The level's GUIDE SHEET (levelsheet.py): a plate in perspective with
    its grid — dim outline off, filled in the brand's blue on."""
    blue = QColor("#2f7df6")
    pts = [QPointF(14, 22), QPointF(58, 22), QPointF(50, 52),
           QPointF(6, 52)]
    from PySide6.QtGui import QPolygonF
    if on:
        fill = QColor(blue)
        fill.setAlpha(150)
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawPolygon(QPolygonF(pts))
    ink = QColor(INK)
    if not on:
        ink.setAlpha(110)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(ink, 3.0 if on else 2.6))
    p.drawPolygon(QPolygonF(pts))
    p.setPen(_pen(ink, 1.6))
    for t in (1 / 3, 2 / 3):          # the grid: across and along
        a = pts[0] + (pts[1] - pts[0]) * t
        b = pts[3] + (pts[2] - pts[3]) * t
        p.drawLine(a, b)
        c = pts[0] + (pts[3] - pts[0]) * t
        d = pts[1] + (pts[2] - pts[1]) * t
        p.drawLine(c, d)


def _ref(p, on: bool) -> None:
    """The level's REFERENCE (an image, a PDF page — refs.py): a picture,
    its hill and its sun — lit (a warm fill, bold) when it shows, a dim
    outline when hidden (as the guide sheet's and the ghost's)."""
    from PySide6.QtGui import QPolygonF
    ink = QColor(INK)
    if not on:
        ink.setAlpha(110)
    frame = QRectF(6, 12, 52, 40)
    if on:
        fill = QColor(ACCENT)
        fill.setAlpha(70)
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawRect(frame)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(ink, 3.0 if on else 2.6))
    p.drawRect(frame)
    p.setPen(_pen(QColor("#e8b04a") if on else ink, 3.0))
    p.drawPolyline(QPolygonF([QPointF(10, 48), QPointF(24, 30),
                              QPointF(33, 40), QPointF(41, 33),
                              QPointF(54, 48)]))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ACCENT) if on else ink)
    p.drawEllipse(QPointF(44, 22), 4.0, 4.0)
    p.setBrush(Qt.NoBrush)


def _foot_rows(p) -> None:
    """A row of columns standing on one strip footing (elevation)."""
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    for x in (8, 27, 46):
        p.drawRect(QRectF(x, 8, 10, 32))
    p.setBrush(ACCENT)
    p.drawRect(QRectF(4, 40, 56, 14))


def _help(p) -> None:
    """A ring with a question mark — the tool's guide."""
    from PySide6.QtGui import QFont
    p.setPen(_pen(ACCENT, 4))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(32, 32), 24, 24)
    f = QFont()
    f.setBold(True)
    f.setPixelSize(34)
    p.setFont(f)
    p.setPen(INK)
    p.drawText(QRectF(8, 8, 48, 48), Qt.AlignCenter, "?")


def _guides(p) -> None:
    """Two dashed guide lines crossing, the crossing marked."""
    p.setPen(_pen(INK, 3.5, dash=True))
    p.drawLine(QPointF(6, 22), QPointF(58, 22))
    p.drawLine(QPointF(40, 6), QPointF(40, 58))
    _dot(p, 40, 22, 6.0)


def _guard(p) -> None:
    """A low wall with balusters over it — the «Low wall» element."""
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(6, 40, 52, 16))                # the low wall
    p.setPen(_pen(INK, 4))
    p.drawLine(QPointF(6, 14), QPointF(58, 14))      # the top rail
    p.setPen(_pen(INK, 3))
    for x in (12, 24, 36, 48):
        p.drawLine(QPointF(x, 14), QPointF(x, 40))


def _glazing(p) -> None:
    """A squared glass panel: its frame, a grid of muntins."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(120)
    p.setPen(Qt.NoPen)
    p.setBrush(glass)
    p.drawRect(QRectF(8, 8, 48, 48))
    p.setPen(_pen(INK, 4))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(8, 8, 48, 48))
    p.setPen(_pen(ACCENT, 3))
    for k in (24, 40):
        p.drawLine(QPointF(k, 8), QPointF(k, 56))
        p.drawLine(QPointF(8, k), QPointF(56, k))


def _interior(p) -> None:
    """A window between two curtains — «Interior»."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(20, 16, 24, 26))
    p.drawLine(QPointF(32, 16), QPointF(32, 42))
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(7, 12, 12, 44))
    p.drawRect(QRectF(45, 12, 12, 44))
    p.setPen(_pen(INK, 4))
    p.drawLine(QPointF(4, 9), QPointF(60, 9))


def _wall_split(p) -> None:
    """A wall in plan cut in two, the cut marked — «Split»."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(4, 24, 24, 16))
    p.drawRect(QRectF(36, 24, 24, 16))
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(32, 10), QPointF(32, 54))


def _wall_join(p) -> None:
    """Two walls in line become one, the seam gone — «Join» (the Split's
    inverse, C2a 12/11/2026)."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(4, 24, 56, 16))
    p.setPen(_pen(ACCENT, 3.5, dash=True))
    p.drawLine(QPointF(32, 14), QPointF(32, 50))
    p.setPen(_pen(ACCENT, 3.5))
    for s in (1, -1):                         # two arrows meeting the seam
        p.drawLine(QPointF(32 - s * 22, 10), QPointF(32 - s * 8, 10))
        p.drawLine(QPointF(32 - s * 13, 6), QPointF(32 - s * 8, 10))
        p.drawLine(QPointF(32 - s * 13, 14), QPointF(32 - s * 8, 10))


def _wall_trim(p) -> None:
    """A wall reaching on to another's face (an arrow) — «Trim / Extend»."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(44, 6, 14, 52))                 # the wall it goes to
    p.drawRect(QRectF(4, 26, 24, 12))                 # the wall that goes
    p.setPen(_pen(ACCENT, 3.5, dash=True))
    p.drawLine(QPointF(28, 32), QPointF(42, 32))
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(36, 26), QPointF(43, 32))
    p.drawLine(QPointF(36, 38), QPointF(43, 32))


def _align(p) -> None:
    """A reference line (dashed) and a block moving onto it — «Align»."""
    p.setPen(_pen(ACCENT, 3.5, dash=True))
    p.drawLine(QPointF(44, 4), QPointF(44, 60))
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(8, 20, 20, 24))
    p.setPen(_pen(ACCENT, 3))
    p.drawLine(QPointF(30, 32), QPointF(41, 32))
    p.drawLine(QPointF(35, 27), QPointF(41, 32))
    p.drawLine(QPointF(35, 37), QPointF(41, 32))


def _surroundings(p) -> None:
    """A street turning a corner round a plot — «Surroundings»."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(8, 8, 28, 28))                 # the plot
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(4, 46), QPointF(36, 46))      # the street's curb
    p.drawArc(QRectF(26, 26, 20, 20), 270 * 16, 90 * 16)
    p.drawLine(QPointF(46, 36), QPointF(46, 4))
    p.setPen(_pen(INK, 2.5, dash=True))
    p.drawLine(QPointF(4, 56), QPointF(40, 56))      # its centre line
    p.drawLine(QPointF(56, 40), QPointF(56, 4))


def _round_corner(p) -> None:
    """A slab's corner rounded, its radius marked — «Round corner» (F1,
    PLANO_CURVAS 13/11/2026)."""
    from PySide6.QtGui import QPainterPath
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    path = QPainterPath(QPointF(8, 56))
    path.lineTo(QPointF(8, 30))
    path.arcTo(QRectF(8, 8, 44, 44), 180, -90)       # the rounded corner
    path.lineTo(QPointF(56, 8))
    p.drawPath(path)
    p.setPen(_pen(ACCENT, 3.5, dash=True))           # the old sharp corner
    p.drawLine(QPointF(8, 30), QPointF(8, 8))
    p.drawLine(QPointF(8, 8), QPointF(30, 8))
    p.setPen(_pen(ACCENT, 3.5))                      # its radius
    p.drawLine(QPointF(30, 30), QPointF(14.5, 14.5))


def _bend_side(p) -> None:
    """A slab's side bent into an arc, the old straight one dashed — «Bend
    side» (F1, PLANO_CURVAS 13/11/2026)."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawLine(QPointF(8, 30), QPointF(8, 56))
    p.drawLine(QPointF(8, 56), QPointF(56, 56))
    p.drawLine(QPointF(56, 56), QPointF(56, 30))
    p.drawArc(QRectF(8, 6, 48, 48), 0, 180 * 16)    # the side, an arc
    p.setPen(_pen(ACCENT, 3.5, dash=True))
    p.drawLine(QPointF(8, 30), QPointF(56, 30))      # where it was straight
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(32, 28), QPointF(32, 10))     # pulled out
    p.drawLine(QPointF(27, 15), QPointF(32, 10))
    p.drawLine(QPointF(37, 15), QPointF(32, 10))


def _pave_path(p) -> None:
    """A garden path: a band bending round a corner, its pavers' joints
    across it — «Paving ▸ Path» (26/11/2026)."""
    path = QPainterPath(QPointF(14, 60))
    path.lineTo(QPointF(14, 34))
    path.quadTo(QPointF(14, 18), QPointF(30, 18))
    path.lineTo(QPointF(60, 18))
    p.setBrush(Qt.NoBrush)
    pen = _pen(ACCENT, 16)
    pen.setCapStyle(Qt.FlatCap)
    p.setPen(pen)                                    # the band
    p.drawPath(path)
    p.setPen(_pen(QColor("#2b2f36"), 2.2))           # its joints
    for a, b in (((6, 50), (22, 50)), ((6, 40), (22, 40)),
                 ((38, 10), (38, 26)), ((50, 10), (50, 26))):
        p.drawLine(QPointF(*a), QPointF(*b))
    p.setPen(_pen(INK, 2.2, dash=True))              # its axis, as drawn
    p.drawPath(path)


def _pave_around(p) -> None:
    """A house seen from above, a sidewalk all round it — «Paving ▸ Around
    the house» (26/11/2026)."""
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)                               # the sidewalk
    p.drawRect(QRectF(6, 6, 52, 52))
    p.setBrush(QColor("#2b2f36"))                    # the house
    p.drawRect(QRectF(17, 17, 30, 30))
    p.setPen(_pen(INK, 4))                           # its walls
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(18, 18, 28, 28))
    p.setPen(_pen(INK, 2.5))
    p.drawLine(QPointF(32, 18), QPointF(32, 34))     # a room inside
    p.setPen(_pen(QColor("#2b2f36"), 1.8))           # the slabs' joints
    for x in (17, 32, 47):
        p.drawLine(QPointF(x, 7), QPointF(x, 15))
        p.drawLine(QPointF(x, 49), QPointF(x, 57))
    for y in (17, 32, 47):
        p.drawLine(QPointF(7, y), QPointF(15, y))
        p.drawLine(QPointF(49, y), QPointF(57, y))


def _pattern(p) -> None:
    """A wall pierced with round holes, its border solid — Tools ▸
    Patterns' «Apply a pattern»."""
    p.setPen(_pen(INK, 3))
    p.setBrush(ACCENT)
    p.drawRect(QRectF(8, 8, 48, 48))
    p.setBrush(QColor("#2b2f36"))
    p.setPen(Qt.NoPen)
    for i in range(3):
        for j in range(3):
            p.drawEllipse(QRectF(15 + i * 13, 15 + j * 13, 10, 10))


def _screen(p) -> None:
    """A screen standing free on the floor, pierced with round holes —
    Tools ▸ Patterns' «Draw a screen»."""
    p.setPen(_pen(INK, 3))
    p.drawLine(QPointF(4, 58), QPointF(60, 58))       # the floor
    p.setBrush(ACCENT)
    p.drawRect(QRectF(14, 6, 36, 50))
    p.setBrush(QColor("#2b2f36"))
    p.setPen(Qt.NoPen)
    for i in range(3):
        for j in range(4):
            p.drawEllipse(QRectF(19 + i * 10, 11 + j * 11, 7, 7))


def _paving(p) -> None:
    """Pavers laid in rows, each row set off — the «Paving» element."""
    p.save()
    p.setClipRect(QRectF(6, 8, 52, 48))
    p.setPen(_pen(QColor("#2b2f36"), 2))
    for row in range(3):
        y = 8 + row * 16
        off = -8 if row % 2 else 0
        for col in range(5):
            x = 6 + off + col * 16
            p.setBrush(INK if (row + col) % 3 == 0 else ACCENT)
            p.drawRect(QRectF(x, y, 16, 16))
    p.restore()


def _block(p) -> None:
    """A box in perspective, its top orange — the «Block» element."""
    from PySide6.QtGui import QPolygonF
    p.setPen(_pen(INK, 3))
    p.setBrush(ACCENT)
    p.drawPolygon(QPolygonF([QPointF(8, 24), QPointF(22, 12), QPointF(56, 12),
                             QPointF(42, 24)]))
    p.setBrush(Qt.NoBrush)
    p.drawPolygon(QPolygonF([QPointF(8, 24), QPointF(42, 24), QPointF(42, 54),
                             QPointF(8, 54)]))
    p.drawPolygon(QPolygonF([QPointF(42, 24), QPointF(56, 12), QPointF(56, 42),
                             QPointF(42, 54)]))


_CUSTOM = {"pattern": _pattern, "screen": _screen, "help": _help, "guides": _guides, "guard": _guard,
           "wall_split": _wall_split, "wall_trim": _wall_trim,
           "wall_join": _wall_join,
           "round_corner": _round_corner, "bend_side": _bend_side,
           "align": _align, "block": _block,
           "surroundings": _surroundings,
           "pave_path": _pave_path, "pave_around": _pave_around,
           "paving": _paving,
           "glazing": _glazing, "interior": _interior, "survey": _survey, "add_point": _add_point, "fit": _fit,
           "excavate": _excavate, "eye": _eye, "eye_off": _eye_off,
           "eye_part": _eye_part,
           "edit": _edit, "ramp": _ramp, "stair": _stair,
           "col_single": _col_single, "col_row": _col_row,
           "col_grid": _col_grid, "col_corners": _col_corners,
           "beam_walls": _beam_walls, "slab_walls": _slab_walls,
           "slab_hole": _slab_hole, "op_door": _op_door,
           "hole_rect": _hole_rect, "hole_rect_c": _hole_rect_c,
           "hole_rect_r": _hole_rect_r, "hole_chain": _hole_chain,
           "hole_circle": _hole_circle,
           "roof_walls": _roof_walls, "doc_sheets": _doc_sheets,
           "doc_open": _doc_open, "doc_pdf": _doc_pdf,
           "doc_rooms": _doc_rooms, "doc_dxf": _doc_dxf, "io": _io,
           "web": _web, "grid_snap": _grid_snap,
           "op_window": _op_window, "op_void": _op_void,
           "foot_pads": _foot_pads, "foot_strips": _foot_strips,
           "foot_rows": _foot_rows, "foot_pad": _foot_pad,
           "foot_strip": _foot_strip, "foot_path": _foot_path,
           "ghost": _ghost, "ghost_on": _ghost_on,
           "sheet": lambda p: _sheet(p, False),
           "sheet_on": lambda p: _sheet(p, True),
           "level_ref": lambda p: _ref(p, False),
           "level_ref_on": lambda p: _ref(p, True)}
_cache: dict[str, QIcon] = {}


def icon(key: str | None) -> QIcon:
    """The host's icon for ``key`` when it has one, else ours, else none."""
    if not key:
        return QIcon()
    if key in _cache:
        return _cache[key]
    ico = QIcon()
    if key in _CUSTOM:
        pm, p = _canvas()
        _CUSTOM[key](p)
        p.end()
        ico = QIcon(pm)
    else:
        try:
            from views.icons import tool_icon
            ico = tool_icon(key)
        except Exception:  # noqa: BLE001 — a missing icon is not an error
            ico = QIcon()
    _cache[key] = ico
    return ico


def ai_badge(height: int = 18) -> tuple[QIcon, QSize]:
    """The AI button's picture and its size on screen: orange sparkles, a blue A,
    a green I (his choice, 2026-11-05). A button's text has one colour, so the
    letters are drawn here; drawn 4× large, the icon reduces it smoothly."""
    scale = 4
    font = QFont()
    font.setBold(True)
    font.setPixelSize(int(height * 7 / 9) * scale)      # 14 px at 18
    fm = QFontMetricsF(font)
    a_w = fm.horizontalAdvance("A")
    start = (height + 3) * scale
    width = start + a_w + fm.horizontalAdvance("I") + scale
    pm = QPixmap(int(width), height * scale)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    p.save()
    p.scale(height * scale / PX, height * scale / PX)
    _sparkles(p)
    p.restore()
    p.setFont(font)
    base = (height * scale + fm.capHeight()) / 2
    p.setPen(QColor("#4d9bff"))
    p.drawText(QPointF(start, base), "A")
    p.setPen(QColor("#5fd38a"))
    p.drawText(QPointF(start + a_w, base), "I")
    p.end()
    return QIcon(pm), QSize(pm.width() // scale, height)


def brand() -> QIcon:
    """The XQ mark (the orange ring round the X — xq.com.br's logo) for
    ArchXQ's tab in the side tray: IngeTrazo 0.6.2's tabs show only an
    icon, and without one ours was a plain «A»."""
    from pathlib import Path
    icon = QIcon()
    here = Path(__file__).resolve().parent / "brand"
    for n in (32, 48, 64):
        f = here / f"xq_logo_{n}.png"
        if f.is_file():
            icon.addFile(str(f), QSize(n, n))
    return icon
