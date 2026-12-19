# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LIBRARY'S WIDE CARDS (PLANO_ICONES.md, etapa 1 — his ask, 10/12/2026):
a card's picture wide and low (3 : 2), the name under it, so a row of
three takes less height. The 451 drawings (``library.PICS``) stay as they
are, drawn on a 96 × 96 square: each one is found where it is drawn on it
(its ink's box) and drawn AGAIN, as vectors, filling the wide picture — a
low wall grows, a tall column keeps its height. A picture with no drawing
behind it (a type of your own, a photo) is fitted the same way from its
pixels.

``wide_picture(key)`` / ``wide_of(icon, key)`` → QIcon, kept once made.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap

#: the picture, in logical pixels (3 : 2) — drawn at ``DPR`` for a sharp
#: card on a high-density screen
W, H = 120, 80
DPR = 2
#: px (logical) kept free round the drawing
MARGIN = 3
#: the most a drawing grows (its lines grow with it: past this they look
#: heavy beside the others)
GROW = 1.6

_cache: dict = {}


def _ink_box(img: QImage):
    """(x0, y0, x1, y1) of the pixels drawn on ``img`` (alpha > 8), or
    None: an empty picture."""
    img = img.convertToFormat(QImage.Format_ARGB32)
    w, h = img.width(), img.height()
    try:
        import numpy as np
        ptr = img.constBits()
        a = np.frombuffer(ptr, np.uint8, count=img.sizeInBytes())
        a = a.reshape(h, img.bytesPerLine())[:, :w * 4].reshape(h, w, 4)
        alpha = a[:, :, 3] > 8
        rows = np.where(alpha.any(axis=1))[0]
        cols = np.where(alpha.any(axis=0))[0]
        if not len(rows):
            return None
        return (int(cols[0]), int(rows[0]), int(cols[-1]) + 1,
                int(rows[-1]) + 1)
    except Exception:  # noqa: BLE001 — slower, never in the way
        x0 = y0 = None
        x1 = y1 = -1
        for y in range(h):
            for x in range(w):
                if (img.pixel(x, y) >> 24) & 0xFF > 8:
                    x0 = x if x0 is None else min(x0, x)
                    y0 = y if y0 is None else min(y0, y)
                    x1, y1 = max(x1, x), max(y1, y)
        return None if x0 is None else (x0, y0, x1 + 1, y1 + 1)


def _fit(box, scale_of_box: float = 1.0):
    """(scale, dx, dy) putting ``box`` (in the source's logical px)
    centred in the wide picture."""
    x0, y0, x1, y1 = (v * scale_of_box for v in box)
    bw, bh = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
    s = min((W - 2 * MARGIN) / bw, (H - 2 * MARGIN) / bh, GROW)
    dx = (W - bw * s) / 2 - x0 * s
    dy = (H - bh * s) / 2 - y0 * s
    return s, dx, dy


def _blank() -> QPixmap:
    pm = QPixmap(W * DPR, H * DPR)
    pm.setDevicePixelRatio(DPR)
    pm.fill(Qt.transparent)
    return pm


def wide_picture(key: str) -> QIcon:
    """``library.picture(key)`` wide: the drawing ``library.PICS[key]``
    drawn again, as vectors, filling the 3 : 2 picture."""
    ck = ("pic", key)
    if ck in _cache:
        return _cache[ck]
    from . import library as LB
    draw = LB.PICS.get(key)
    if draw is None:
        _cache[ck] = wide_of(LB.picture(key), ck)
        return _cache[ck]
    # (where it is drawn: read off the square picture already made — not
    # drawn again only to be measured)
    src = LB.picture(key).pixmap(QSize(LB.PX, LB.PX))
    box = _ink_box(src.toImage())
    pm = _blank()
    if box is not None:
        r = src.devicePixelRatio() or 1.0
        s, dx, dy = _fit(box, 1.0 / r)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(dx, dy)
        p.scale(s, s)
        try:
            draw(p)
        finally:
            p.end()
    _cache[ck] = QIcon(pm)
    return _cache[ck]


def wide_of(icon: QIcon, key=None) -> QIcon:
    """Any square card picture (a type of your own, a photo) fitted to the
    wide picture from its pixels (``key``: kept under it)."""
    if key is not None and key in _cache:
        return _cache[key]
    src = icon.pixmap(QSize(192, 192))
    img = src.toImage()
    box = _ink_box(img)
    pm = _blank()
    if box is not None:
        r = src.devicePixelRatio() or 1.0
        x0, y0, x1, y1 = (v / r for v in box)
        s, dx, dy = _fit((x0, y0, x1, y1))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(QRectF(x0 * s + dx, y0 * s + dy, (x1 - x0) * s,
                            (y1 - y0) * s), src,
                     QRectF(box[0], box[1], box[2] - box[0],
                            box[3] - box[1]))
        p.end()
    out = QIcon(pm)
    if key is not None:
        _cache[key] = out
    return out


def clear() -> None:
    """Forget the pictures made (a type of your own edited)."""
    _cache.clear()
