# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""TRACING OVER A REFERENCE: the walls already drawn stand out (his screen,
26/11/2026 — over the PDF, the drawn walls were white with the PDF's blue
lines across them, its doors and windows seen «under» them, just as the
walls still to draw: «estou perdido»).

While the level's reference (a PDF page, an image, a DXF) is shown in the
plan, each wall drawn is filled light blue, outlined in the Tools blue, OVER
the reference's lines: blue = drawn; the drawing as it is = still to do (as
Revit / ArchiCAD keep the model strong over a halftone underlay). Without a
reference the plan stays as it was (white walls, his call 2026-10-02). Only
painted on the view: the file, the sheets, the 3D view never see it."""
from __future__ import annotations

#: the fill of a wall drawn (opaque: the reference's lines under it gone)
FILL = "#d6e5fd"
#: its outline — the Tools blue (feedback: maquete Tools, #2f7df6)
INK = "#2f7df6"
#: SEEN THROUGH (Wireframe, X-ray): the same blue, see-through — the wall
#: still seen, the drawing's openings under it too (his ask, 26/11/2026: in
#: Wireframe the walls vanished, and he had gone to it to see the openings
#: he was to draw in them). The Tools blue this strong over white is FILL.
SEE_ALPHA = 0.22


def wanted(plan_on: bool, terrain: bool, eye_on: bool,
           pictures_shown: bool, drawing_shown: bool) -> bool:
    """Fill the drawn walls now? In the plan of a level (not the terrain),
    its eye on, and a reference of it shown — in any look (see-through in
    Wireframe / X-ray: ``paint(see_through=True)``)."""
    return bool(plan_on and not terrain and eye_on
                and (pictures_shown or drawing_shown))


def loops(walls: list, shown_ids) -> list:
    """[(outer, [holes])] in plan (metres) of the walls drawn and seen —
    joined as the model builds them (``walls.plan``)."""
    from . import walls as W
    shown = set(shown_ids)
    mine = [w for w in walls if w.get("id") in shown]
    if not mine:
        return []
    out = []
    for wid, pieces in W.plan(mine).items():
        for pc in pieces:
            out.append(([tuple(p[:2]) for p in pc["outer"]],
                        [[tuple(p[:2]) for p in h]
                         for h in pc.get("holes") or []]))
    return out


def paint(painter, rings: list, z: float, to_pixel,
          see_through: bool = False) -> int:
    """The rings filled (holes left open) and outlined — the fill opaque,
    or see-through (``SEE_ALPHA``) in Wireframe / X-ray. ``to_pixel(x, y,
    z)`` → (px, py) or None. How many were painted."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainterPath, QPen, QPolygonF
    # each piece its own path: two pieces touching at a corner never cancel
    # one another out (odd-even only between a piece and its own holes)
    paths = []
    for outer, holes in rings:
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        ok = True
        for ring in [outer, *holes]:
            pts = [to_pixel(x, y, z) for x, y in ring]
            if len(pts) < 3 or not all(pts):
                ok = False
                break
            path.addPolygon(QPolygonF([QPointF(*p) for p in pts]))
            path.closeSubpath()
        if ok:
            paths.append(path)
    if not paths:
        return 0
    painter.save()
    painter.setRenderHint(painter.RenderHint.Antialiasing)
    painter.setPen(Qt.NoPen)
    if see_through:
        fill = QColor(INK)
        fill.setAlphaF(SEE_ALPHA)
    else:
        fill = QColor(FILL)
    painter.setBrush(fill)
    for path in paths:                   # all filled first, then the ink:
        painter.drawPath(path)           # a neighbour's fill never hides it
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor(INK), 1.3))
    for path in paths:
        painter.drawPath(path)
    painter.restore()
    return len(paths)
