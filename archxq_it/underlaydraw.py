# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A level's imported drawing (a DXF's, a PDF page's lines) over the view,
fast: all its lines put on the screen AT ONCE, by the camera's matrix.

One by one (the host's ``_world_to_pixel``, which works the camera out
again for each point) a PDF of 13 000 lines took 0.4 s a frame: the view
went by jerks as the wall was drawn over it (his test, 25/11/2026). The
lines are kept as an array, made again only when the drawing changes;
those off the screen or behind the camera are not drawn.
"""
from __future__ import annotations

import numpy as np

#: the drawing as arrays: (segs list's id, its length, the walls' layers)
_CACHE: dict = {"key": None}


def _arrays(segs, at):
    """(ends [n, 2, 2], walls' layer [n] as bool) — kept while ``segs``
    is the same list."""
    key = (id(segs), len(segs), None if at is None else tuple(sorted(at)))
    if _CACHE["key"] != key:
        ends = np.array([[s[0], s[1], s[2], s[3]] for s in segs],
                        dtype=float).reshape(-1, 2, 2)
        main = np.array([at is None or (len(s) > 4 and s[4] in at)
                         for s in segs], dtype=bool)
        _CACHE.update(key=key, ends=ends, main=main, segs=segs)
    return _CACHE["ends"], _CACHE["main"]


def project(M, W: float, H: float, ends, z: float):
    """Screen points of ``ends`` ([n, 2, 2], at height z) by the
    view-projection matrix M (4×4, as the host's ``_np_mvp``), as the
    host's ``_world_to_pixel``: (pixels [n, 2, 2], shown [n] bool — both
    ends in front of the camera, and the line on the screen)."""
    n = len(ends)
    if not n:
        return np.zeros((0, 2, 2)), np.zeros(0, dtype=bool)
    P = np.empty((n * 2, 4))
    P[:, :2] = ends.reshape(-1, 2)
    P[:, 2] = z
    P[:, 3] = 1.0
    hom = P @ np.asarray(M, dtype=float).T
    w = hom[:, 3]
    front = w > 1e-9
    safe = np.where(front, w, 1.0)
    px = np.empty((n * 2, 2))
    px[:, 0] = (hom[:, 0] / safe + 1.0) / 2.0 * W
    px[:, 1] = (1.0 - hom[:, 1] / safe) / 2.0 * H
    px = px.reshape(n, 2, 2)
    front = front.reshape(n, 2).all(axis=1)
    lo, hi = px.min(axis=1), px.max(axis=1)
    on = (hi[:, 0] >= 0) & (lo[:, 0] <= W) & (hi[:, 1] >= 0) \
        & (lo[:, 1] <= H)
    return px, front & on


def lines_of(viewport, segs, at, z: float):
    """([QLineF] of the other layers, [QLineF] of the walls' layers) of the
    drawing ``segs`` at height z, as the view shows them now."""
    from PySide6.QtCore import QLineF
    ends, main = _arrays(segs, at)
    px, shown = project(viewport._np_mvp(), viewport.width(),
                        viewport.height(), ends, z)
    out = ([], [])
    for i in np.nonzero(shown)[0].tolist():
        (ax, ay), (bx, by) = px[i].tolist()
        out[1 if main[i] else 0].append(QLineF(ax, ay, bx, by))
    return out
