# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BLUEPRINT CARDS IN 3D (PLANO_ICONES.md etapa 2, 10/12/2026): the
cards whose old drawing is a flat cut (a wall's thickness, a slab, a beam,
a column, a stair from above, a roof from the front) drawn instead as the
thing itself, seen from above at 30° — white see-through faces, the top
the strongest, white edges over them (the blueprint of cardstyle.py).

``ISO[key](painter)`` draws on the library's 96 × 96 square, fitted to it.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (QBrush, QColor, QPainter, QPainterPath, QPen,
                           QPolygonF)

C30, S30 = math.cos(math.radians(30)), math.sin(math.radians(30))
#: a face's whiteness by where it looks: up, to the right (+x), to the
#: left (+y) — the light comes from above
TOP, RIGHT, LEFT = 92, 58, 36
EDGE, DETAIL = 235, 125
#: the square's margin (px)
MARGIN = 4.0


def _proj(q):
    x, y, z = q
    return ((x - y) * C30, (x + y) * S30 - z)


def _normal(pts):
    """A polygon's normal (Newell), by its winding (counter-clockwise seen
    from where it points)."""
    nx = ny = nz = 0.0
    for i in range(len(pts)):
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[(i + 1) % len(pts)]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    return nx, ny, nz


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _add(a, b):
    return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def _turn(a, b, c) -> float:
    """The degrees an outline turns at ``b``."""
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    w = (c[0] - b[0], c[1] - b[1], c[2] - b[2])
    lu, lw = math.sqrt(_dot(u, u)), math.sqrt(_dot(w, w))
    if lu < 1e-9 or lw < 1e-9:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, _dot(u, w) / (lu * lw)))))


class Scene:
    """Faces and lines in 3D (metres, Z up), drawn fitted to the square,
    in the order they were put in (back first)."""

    def __init__(self):
        self.items = []

    def face(self, pts, alpha=TOP, edge=EDGE, width=1.3):
        self.items.append(("face", [tuple(q) for q in pts], alpha, edge,
                           width))

    def holed(self, pts, holes, alpha=TOP):
        """A face with holes, no edge (a feature ceiling's — its holes cut
        out, never strips side by side: their seams showed)."""
        self.items.append(("face", [tuple(q) for q in pts], alpha, 0, 0.0,
                           [[tuple(q) for q in h] for h in holes]))

    def line(self, a, b, alpha=DETAIL, width=0.8):
        self.items.append(("line", [tuple(a), tuple(b)], alpha, 0, width))

    def box(self, x, y, z, dx, dy, dz, tones=(TOP, RIGHT, LEFT)):
        """A box: the three faces seen (its top, its +x side, its +y
        side)."""
        X, Y, Z = x + dx, y + dy, z + dz
        self.face([(X, y, z), (X, Y, z), (X, Y, Z), (X, y, Z)], tones[1])
        self.face([(x, Y, z), (X, Y, z), (X, Y, Z), (x, Y, Z)], tones[2])
        self.face([(x, y, Z), (X, y, Z), (X, Y, Z), (x, Y, Z)], tones[0])

    def cylinder_s(self, x0, x1, y, z, r, n=14):
        """A round bar lying along x (a curtain's rod)."""
        ring = [(y + r * math.cos(math.tau * k / n),
                 z + r * math.sin(math.tau * k / n)) for k in range(n)]
        self.face([(x0, *ring[0]), (x1, *ring[0]), (x1, *ring[n // 2]),
                   (x0, *ring[n // 2])], 230, 0)
        for k in (n // 4, n - n // 4):
            self.line((x0, *ring[k]), (x1, *ring[k]), EDGE, 1.2)
        for x in (x0, x1):
            for k in range(n):
                self.line((x, *ring[k]), (x, *ring[(k + 1) % n]), EDGE, 1.0)

    def ring(self, x, y, z, r, n=16):
        """A ring round a bar along x."""
        p = [(x, y + r * math.cos(math.tau * k / n),
              z + r * math.sin(math.tau * k / n)) for k in range(n + 1)]
        for a, b in zip(p, p[1:]):
            self.line(a, b, EDGE, 1.8)

    def cylinder(self, cx, cy, z0, z1, r, n=40):
        """A round column: its side (the silhouette) and its top."""
        ring = [(cx + r * math.cos(2 * math.pi * i / n),
                 cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        # the side seen: the half of the ring towards the viewer (+x +y)
        a0 = math.radians(-45.0)
        half = [(cx + r * math.cos(a0 + math.pi * i / 20),
                 cy + r * math.sin(a0 + math.pi * i / 20))
                for i in range(21)]
        side = ([(x, y, z0) for x, y in half]
                + [(x, y, z1) for x, y in reversed(half)])
        self.face(side, RIGHT)
        self.face([(x, y, z1) for x, y in ring], TOP)

    def solid(self, faces, glass=False, edge=EDGE, width=1.2, cull=True,
              shade=1.0):
        """Faces of a solid, lit by their normal and put far to near; a
        face looking away is left out (``cull``) or turned round."""
        got = []
        for f in faces:
            n = _normal(f)
            if _front(n) <= 1e-9:
                if cull:
                    continue
                n = (-n[0], -n[1], -n[2])
            depth = sum(q[0] + q[1] + q[2] for q in f) / len(f)
            got.append((depth, f, int(_tone(n, glass) * shade)))
        got.sort(key=lambda t: t[0])
        for _d, f, a in got:
            self.face(f, a, edge, width)

    def prism(self, base, v, glass=False, shade=1.0, sharp=25.0):
        """A planar outline (3D points) swept along ``v``: its sides seen
        (far to near, no edges of their own: a curve stays smooth), a line
        down each sharp corner and along the foot, then its near end."""
        if _dot(_normal(base), v) > 0:
            base = list(reversed(base))        # the foot looks away from v
        n = len(base)
        top = [_add(q, v) for q in base]
        sides = []
        for i in range(n):
            a, b = base[i], base[(i + 1) % n]
            f = [b, a, _add(a, v), _add(b, v)]
            nm = _normal(f)
            sides.append((_front(nm) > 1e-9, f, nm))
        order = sorted((i for i in range(n) if sides[i][0]),
                       key=lambda i: sum(q[0] + q[1] + q[2]
                                         for q in sides[i][1]))
        for i in order:
            self.face(sides[i][1], int(_tone(sides[i][2], glass) * shade),
                      0)
        for i in range(n):                     # its corners and its foot
            prev, cur = sides[i - 1], sides[i]
            if not (prev[0] or cur[0]):
                continue
            if cur[0]:
                self.line(base[i], base[(i + 1) % n], EDGE, 1.1)
            if prev[0] != cur[0] or _turn(base[i - 1], base[i],
                                          base[(i + 1) % n]) > sharp:
                self.line(base[i], top[i], EDGE, 1.1)
        cap = list(reversed(top))
        if _front(_normal(cap)) > 1e-9:
            self.face(cap, int(_tone(_normal(cap), glass) * shade), EDGE,
                      1.2)
        else:
            self.face(base, int(_tone(_normal(base), glass) * shade), EDGE,
                      1.2)

    def turn(self, deg: float) -> "Scene":
        """Turn it all round the vertical (counter-clockwise from above):
        a face looking +x or +y stays seen up to 45°, and comes more in
        front of the viewer — a wall's elevation, a beam's end."""
        c, sn = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        def tq(qs):
            return [(x * c - y * sn, x * sn + y * c, z) for x, y, z in qs]
        # (a holed face carries its holes after: turned too)
        self.items = [(k, tq(qs), a, e, w, *[[tq(h) for h in m]
                                             for m in more])
                      for k, qs, a, e, w, *more in self.items]
        return self

    # -- drawing -------------------------------------------------------------
    def draw(self, p: QPainter, size: float = 96.0) -> None:
        pts = [_proj(q) for it in self.items for q in it[1]]
        if not pts:
            return
        x0 = min(a for a, _b in pts)
        x1 = max(a for a, _b in pts)
        y0 = min(b for _a, b in pts)
        y1 = max(b for _a, b in pts)
        k = min((size - 2 * MARGIN) / max(x1 - x0, 1e-6),
                (size - 2 * MARGIN) / max(y1 - y0, 1e-6))
        ox = (size - (x1 - x0) * k) / 2 - x0 * k
        oy = (size - (y1 - y0) * k) / 2 - y0 * k

        def at(q):
            a, b = _proj(q)
            return QPointF(ox + a * k, oy + b * k)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        for kind, qs, alpha, edge, width, *more in self.items:
            # (straight to QPainter: cardstyle's white painter would make
            # these whites again)
            if kind == "face" and more and more[0]:      # with holes
                path = QPainterPath()
                path.setFillRule(Qt.OddEvenFill)
                for ring in [qs, *more[0]]:
                    path.addPolygon(QPolygonF([at(q) for q in ring]))
                    path.closeSubpath()
                QPainter.setPen(p, Qt.NoPen)
                QPainter.setBrush(p, QBrush(QColor(255, 255, 255, alpha)))
                p.drawPath(path)
            elif kind == "face":
                poly = QPolygonF([at(q) for q in qs])
                QPainter.setBrush(p, QBrush(QColor(255, 255, 255, alpha)))
                if edge:
                    pen = QPen(QColor(255, 255, 255, edge), width)
                    pen.setJoinStyle(Qt.RoundJoin)
                    QPainter.setPen(p, pen)
                else:
                    QPainter.setPen(p, Qt.NoPen)
                p.drawPolygon(poly)
            else:
                pen = QPen(QColor(255, 255, 255, alpha), width)
                pen.setCapStyle(Qt.RoundCap)
                QPainter.setPen(p, pen)
                p.drawLine(at(qs[0]), at(qs[1]))
        p.restore()


# ---- the things -------------------------------------------------------------
L_WALL, H_WALL = 3.0, 2.2


def _wall(t: float, look: str | None = None) -> Scene:
    """A wall of thickness ``t`` (m; drawn 2.5× thick, so 10, 15 and 20
    cm tell apart), its face's look on its long side."""
    s = Scene()
    T = t * 2.5
    s.box(0, 0, 0, L_WALL, T, H_WALL)
    y, L, H = T, L_WALL, H_WALL

    def hline(z):
        s.line((0, y, z), (L, y, z))

    def vline(x, z0=0.0, z1=H):
        s.line((x, y, z0), (x, y, z1))
    if look == "brick" or look == "block":
        ch, cw = (0.22, 0.5) if look == "brick" else (0.4, 0.8)
        n = int(H / ch)
        for i in range(1, n + 1):
            hline(min(i * ch, H))
        for i in range(n + 1):
            off = (cw / 2) * (i % 2)
            x = off + cw
            while x < L - 0.05:
                vline(x, i * ch, min((i + 1) * ch, H))
                x += cw
    elif look == "boards_v":
        x = 0.25
        while x < L - 0.05:
            vline(x)
            x += 0.25
    elif look == "boards_h":
        for i in range(1, int(H / 0.2) + 1):
            hline(i * 0.2)
    elif look == "concrete":
        for x in (1.0, 2.0):
            vline(x)
        hline(H / 2)
        for xi in (0.5, 1.5, 2.5):
            for zi in (0.55, 1.65):
                s.line((xi - 0.03, y, zi), (xi + 0.03, y, zi), 200, 1.6)
    elif look == "glass_block":
        for i in range(1, int(H / 0.3) + 1):
            hline(i * 0.3)
        x = 0.3
        while x < L - 0.05:
            vline(x)
            x += 0.3
    elif look == "render":
        s.line((0.2, y, 0.25), (L - 0.2, y, 0.25), 70, 0.6)
    return s


def _slab(t: float) -> Scene:
    """A slab of thickness ``t`` on its four columns."""
    s = Scene()
    L, W, h, c = 3.0, 2.2, 1.0, 0.14
    # (the one at the back is hidden behind the slab: seen through it, it
    # looked a post standing on it)
    for x, y in ((L - 0.1 - c, 0.1), (0.1, W - 0.1 - c),
                 (L - 0.1 - c, W - 0.1 - c)):
        s.box(x, y, 0, c, c, h, (TOP, RIGHT - 15, LEFT - 10))
    s.box(0, 0, h, L, W, t * 2.5)
    return s


def _beam(w: float, h: float) -> Scene:
    """A beam of ``w`` × ``h`` (cm) on two columns."""
    s = Scene()
    L, H = 3.0, 1.8
    c = 0.26
    W, D = w / 100 * 1.6, h / 100 * 1.6
    s.box(0, 0, 0, c, c, H)
    s.box(L - c, 0, 0, c, c, H)
    s.box(-0.1, (c - W) / 2, H, L + 0.2, W, D)
    return s


def _col_rect() -> Scene:
    s = Scene()
    s.face([(-0.5, -0.5, 0), (1.0, -0.5, 0), (1.0, 1.0, 0), (-0.5, 1.0, 0)],
           18, 90, 0.8)
    s.box(0, 0, 0, 0.5, 0.5, 2.6)
    return s


def _col_round() -> Scene:
    s = Scene()
    s.face([(-0.5, -0.5, 0), (1.0, -0.5, 0), (1.0, 1.0, 0), (-0.5, 1.0, 0)],
           18, 90, 0.8)
    s.cylinder(0.25, 0.25, 0, 2.6, 0.27)
    return s


def _steps(s, x, y, w, n, rise, run, z0=0.0, axis="y"):
    """A flight of ``n`` steps going up along -``axis`` (so the risers
    face the viewer), from ``z0``."""
    for i in range(n):
        if axis == "y":
            s.box(x, y + (n - 1 - i) * run, z0, w, run, (i + 1) * rise)
        else:
            s.box(x + (n - 1 - i) * run, y, z0, run, w, (i + 1) * rise)


def _stair(kind: str) -> Scene:
    s = Scene()
    if kind == "straight":
        _steps(s, 0, 0, 1.0, 8, 0.18, 0.28)
    elif kind == "l":
        # up from the front to the landing at the back, then on up to the
        # right
        land = 6 * 0.18
        _steps(s, 0, 1.0, 1.0, 5, 0.18, 0.28, 0.0)
        s.box(0, 0, 0, 1.0, 1.0, land)
        for i in range(5):
            s.box(1.0 + i * 0.28, 0, 0, 0.28, 1.0, land + (i + 1) * 0.18)
    else:  # "u"
        # up from the front to the landing at the back, then on up
        # towards the front again, beside the first flight
        land = 6 * 0.18
        _steps(s, 0, 1.0, 1.0, 5, 0.18, 0.28, 0.0)
        s.box(0, 0, 0, 2.1, 1.0, land)
        for i in range(5):
            s.box(1.1, 1.0 + i * 0.28, 0, 1.0, 0.28, land + (i + 1) * 0.18)
    return s


def _wedge(s, x, y, w, L, h, z0=0.0):
    """A ramp's run: up from the viewer (+y end low) to the back."""
    s.face([(x + w, y, z0), (x + w, y + L, z0), (x + w, y, z0 + h)], RIGHT)
    s.face([(x, y, z0 + h), (x + w, y, z0 + h), (x + w, y + L, z0),
            (x, y + L, z0)], TOP)


def _ramp(kind: str) -> Scene:
    s = Scene()
    if kind == "straight":
        _wedge(s, 0, 0, 1.2, 4.0, 0.6)
    elif kind == "L":
        # up from the front to the landing at the back, then on up to the
        # right
        _wedge(s, 0, 1.2, 1.2, 2.8, 0.5, 0.0)
        s.box(0, 0, 0, 1.2, 1.2, 0.5)
        s.face([(1.2, 1.2, 0), (4.0, 1.2, 0), (4.0, 1.2, 1.0),
                (1.2, 1.2, 0.5)], LEFT)
        s.face([(4.0, 0, 0), (4.0, 1.2, 0), (4.0, 1.2, 1.0),
                (4.0, 0, 1.0)], RIGHT)
        s.face([(1.2, 0, 0.5), (4.0, 0, 1.0), (4.0, 1.2, 1.0),
                (1.2, 1.2, 0.5)], TOP)
    else:  # "U"
        # up to the landing at the back, then on up towards the front
        _wedge(s, 0, 1.0, 1.2, 3.0, 0.5, 0.0)
        s.box(0, 0, 0, 2.6, 1.0, 0.5)
        s.face([(2.6, 1.0, 0), (2.6, 4.0, 0), (2.6, 4.0, 1.0),
                (2.6, 1.0, 0.5)], RIGHT)
        s.face([(1.4, 4.0, 0), (2.6, 4.0, 0), (2.6, 4.0, 1.0),
                (1.4, 4.0, 1.0)], LEFT)
        s.face([(1.4, 1.0, 0.5), (2.6, 1.0, 0.5), (2.6, 4.0, 1.0),
                (1.4, 4.0, 1.0)], TOP)
    return s


# a roof: on a house box L × W, walls up to H
RL, RW, RH, RO = 3.0, 2.2, 1.3, 0.18


def _house(s, gable_end=None):
    """The walls under a roof (``gable_end``: the +x end's top point, a
    gable wall up to it)."""
    s.box(0, 0, 0, RL, RW, RH, (40, RIGHT - 18, LEFT - 12))
    if gable_end is not None:
        s.face([(RL, 0, RH), (RL, RW, RH), (RL, RW / 2, gable_end)],
               RIGHT - 18)


def _roof(kind: str) -> Scene:
    s = Scene()
    o, top = RO, RH
    if kind == "gable":
        r = RH + 0.9
        _house(s, r)
        s.face([(-o, RW / 2, r), (RL + o, RW / 2, r),
                (RL + o, RW + o, top - 0.1), (-o, RW + o, top - 0.1)], TOP)
        s.face([(RL + o, -o, top - 0.1), (RL + o, RW / 2, r),
                (RL + o, RW + o, top - 0.1)], 0, EDGE, 1.3)
        for i in range(1, 7):
            x = -o + i * (RL + 2 * o) / 7
            s.line((x, RW / 2, r), (x, RW + o, top - 0.1))
    elif kind == "hip":
        r = RH + 0.8
        _house(s)
        a, b = RW / 2, RL - RW / 2
        s.face([(a, RW / 2, r), (b, RW / 2, r), (RL + o, RW + o, top),
                (-o, RW + o, top)], TOP)
        s.face([(b, RW / 2, r), (RL + o, -o, top), (RL + o, RW + o, top)],
               RIGHT + 10)
    elif kind == "flat":
        _house(s)
        s.box(-o, -o, top, RL + 2 * o, RW + 2 * o, 0.16)
    elif kind == "shed":
        hi = RH + 0.9
        s.box(0, 0, 0, RL, RW, RH, (40, RIGHT - 18, LEFT - 12))
        s.face([(RL, 0, RH), (RL, RW, RH), (RL, 0, hi - 0.1)], RIGHT - 18)
        s.face([(-o, -o, hi), (RL + o, -o, hi), (RL + o, RW + o, top - 0.05),
                (-o, RW + o, top - 0.05)], TOP)
    elif kind == "butterfly":
        lo, hi = RH + 0.3, RH + 0.8
        s.box(0, 0, 0, RL, RW, RH, (40, RIGHT - 18, LEFT - 12))
        s.face([(RL, 0, RH), (RL, RW, RH), (RL, RW, hi), (RL, RW / 2, lo),
                (RL, 0, hi)], RIGHT - 18)
        s.face([(-o, -o, hi), (RL + o, -o, hi), (RL + o, RW / 2, lo),
                (-o, RW / 2, lo)], TOP - 20)
        s.face([(-o, RW / 2, lo), (RL + o, RW / 2, lo),
                (RL + o, RW + o, hi), (-o, RW + o, hi)], TOP)
    elif kind == "mansard":
        k, r = 0.45, RH + 1.0
        m = RH + 0.75
        _house(s)
        s.face([(k, RW - k, m), (RL - k, RW - k, m), (RL + o, RW + o, top),
                (-o, RW + o, top)], TOP - 10)
        s.face([(RL - k, k, m), (RL + o, -o, top), (RL + o, RW + o, top),
                (RL - k, RW - k, m)], RIGHT)
        s.face([(k, k, m), (RL - k, k, m), (RL - k, RW - k, m),
                (k, RW - k, m)], TOP, EDGE, 1.0)
        s.face([(k + 0.4, RW / 2, r), (RL - k - 0.4, RW / 2, r),
                (RL - k, RW - k, m), (k, RW - k, m)], TOP)
        del r
    elif kind == "hidden":
        _house(s)
        p_ = 0.35
        s.box(0, 0, top, RL, 0.12, p_)
        s.box(0, 0, top, 0.12, RW, p_)
        s.face([(0.12, 0.12, top + 0.25), (RL - 0.12, 0.12, top + 0.25),
                (RL - 0.12, RW - 0.12, top + 0.05),
                (0.12, RW - 0.12, top + 0.05)], 40, 120, 0.8)
        s.box(RL - 0.12, 0, top, 0.12, RW, p_)
        s.box(0, RW - 0.12, top, RL, 0.12, p_)
    return s


def _draw(make):
    return lambda p: make().draw(p)


ISO = {
    "wall_10": _draw(lambda: _wall(0.10)),
    "wall_15": _draw(lambda: _wall(0.15)),
    "wall_20": _draw(lambda: _wall(0.20)),
    **{"wall_look_" + k: _draw(lambda k=k: _wall(0.2, k))
       for k in ("render", "concrete", "brick", "block", "boards_v",
                 "boards_h", "glass_block")},
    "slab_12": _draw(lambda: _slab(0.12)),
    "slab_15": _draw(lambda: _slab(0.15)),
    "slab_20": _draw(lambda: _slab(0.20)),
    "beam_s": _draw(lambda: _beam(15, 40)),
    "beam_m": _draw(lambda: _beam(20, 45)),
    "beam_l": _draw(lambda: _beam(20, 60)),
    "col_rect": _draw(_col_rect),
    "col_round": _draw(_col_round),
    "stair_straight": _draw(lambda: _stair("straight")),
    "stair_l": _draw(lambda: _stair("l")),
    "stair_u": _draw(lambda: _stair("u")),
    "ramp_straight": _draw(lambda: _ramp("straight")),
    "ramp_l": _draw(lambda: _ramp("L")),
    "ramp_u": _draw(lambda: _ramp("U")),
    **{"roof_" + k: _draw(lambda k=k: _roof(k))
       for k in ("gable", "hip", "flat", "shed", "butterfly", "mansard",
                 "hidden")},
}


# ---- the main ones still flat (his call 11/12/2026: «só os principais
# hoje»): slabs with layers, towers, profile roofs, canopies --------------------
def _front(n):
    """How much a face with normal ``n`` looks at the viewer (the line of
    sight is (1, 1, 1)): > 0 seen."""
    return n[0] + n[1] + n[2]


def _tone(n, glass=False):
    """A face's whiteness from its normal (the light from above and the
    right); glass fainter."""
    ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
    up, right = n[2] / ln, max(n[0] / ln, 0.0)
    a = LEFT + (TOP - LEFT) * max(up, 0.0) + (RIGHT - LEFT) * right * 0.6
    return int(a * (0.45 if glass else 1.0))


def _layered(layers, top: str) -> Scene:
    """A slab with layers: the plate, its layers as bands on its two edges
    seen, and its top's look (``top``: tiles / boards / roof)."""
    s = Scene()
    L, W = 3.0, 2.2
    tot = sum(la["t"] for la in layers)
    T = 0.5                                   # drawn thick: the bands read
    k = T / tot
    s.box(0, 0, 0, L, W, T)
    z = T
    for la in layers[:-1]:                    # a line under each layer
        z -= la["t"] * k
        s.line((L, 0, z), (L, W, z), 150, 0.7)
        s.line((0, W, z), (L, W, z), 150, 0.7)
    if top == "tiles":
        for i in range(1, 6):
            s.line((i * L / 6, 0, T), (i * L / 6, W, T), 120, 0.6)
        for j in range(1, 4):
            s.line((0, j * W / 4, T), (L, j * W / 4, T), 120, 0.6)
    elif top == "boards":
        for j in range(1, 10):
            s.line((0, j * W / 10, T), (L, j * W / 10, T), 110, 0.55)
    elif top == "roof":                       # its fall to a drain
        s.line((0.2, 0.2, T), (L / 2, W / 2, T), 110, 0.6)
        s.line((L - 0.2, 0.2, T), (L / 2, W / 2, T), 110, 0.6)
        s.line((L - 0.2, W - 0.2, T), (L / 2, W / 2, T), 110, 0.6)
        s.line((0.2, W - 0.2, T), (L / 2, W / 2, T), 110, 0.6)
    return s


def _ceiling_iso() -> Scene:
    """A ceiling hung under its slab."""
    s = Scene()
    L, W = 3.0, 2.2
    s.box(0, 0, 0.9, L, W, 0.3, (60, RIGHT - 10, LEFT - 8))
    for x, y in ((0.6, 0.5), (2.4, 0.5), (0.6, 1.7), (2.4, 1.7)):
        s.line((x, y, 0.9), (x, y, 0.06), 150, 0.8)   # its hangers
    s.box(0, 0, 0, L, W, 0.06)
    for i in range(1, 5):
        s.line((i * L / 5, W, 0.06), (i * L / 5, 0, 0.06), 90, 0.5)
    return s


def _block_iso() -> Scene:
    """A rib-and-block slab: its ribs, the blocks between, the topping."""
    s = Scene()
    L, W = 3.0, 2.2
    n = 5
    for i in range(n):
        y = i * W / n
        s.box(0, y, 0, L, 0.12, 0.3, (TOP - 20, RIGHT, LEFT))     # a rib
        s.box(0, y + 0.12, 0.05, L, W / n - 0.12, 0.25,
              (50, RIGHT - 20, LEFT - 15))                         # blocks
        for xi in range(1, 6):
            s.line((xi * L / 6, y + 0.12, 0.3), (xi * L / 6, y + W / n, 0.3),
                   90, 0.5)
    s.box(0, 0, 0.3, L, W, 0.12)                                   # topping
    return s


def _pergola_iso() -> Scene:
    """A pergola: four posts, two beams, its slats."""
    s = Scene()
    L, W, H, c = 3.0, 2.2, 1.6, 0.14
    for x, y in ((L - c, 0), (0, W - c), (L - c, W - c)):
        s.box(x, y, 0, c, c, H)
    s.box(-0.1, 0, H, L + 0.2, 0.14, 0.2)
    s.box(-0.1, W - 0.14, H, L + 0.2, 0.14, 0.2)
    for i in range(9):
        s.box(0.05 + i * (L - 0.15) / 8, -0.15, H + 0.2, 0.06, W + 0.3,
              0.14)
    return s


def _revolve(s, prof, n=32, edge=70, cx=0.0, cy=0.0, ring_lines=True):
    """A surface of revolution (``prof``: [(r, z)…] bottom → top), its
    faces seen (the ones looking at the viewer), lit by their normal."""
    ang = [2 * math.pi * i / n + math.pi / n for i in range(n + 1)]
    quads, sil = [], []
    for j in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[j], prof[j + 1]
        seen = []
        for i in range(n):
            a, b = ang[i], ang[i + 1]
            pts = [(cx + r0 * math.cos(a), cy + r0 * math.sin(a), z0),
                   (cx + r0 * math.cos(b), cy + r0 * math.sin(b), z0),
                   (cx + r1 * math.cos(b), cy + r1 * math.sin(b), z1),
                   (cx + r1 * math.cos(a), cy + r1 * math.sin(a), z1)]
            m = (a + b) / 2
            dz = z1 - z0
            dr = r0 - r1
            nrm = (math.cos(m) * dz, math.sin(m) * dz, dr)
            seen.append(_front(nrm) > 1e-6)
            if seen[-1]:
                quads.append((pts, _tone(nrm)))
        # its outline: where a face seen meets one not seen
        for i in range(n):
            if seen[i] != seen[(i + 1) % n]:
                b = ang[i + 1]
                sil.append(((cx + r0 * math.cos(b), cy + r0 * math.sin(b),
                             z0),
                            (cx + r1 * math.cos(b), cy + r1 * math.sin(b),
                             z1)))
    for pts, a in quads:
        s.face(pts, a, edge, 0.5)
    for a, b in sil:
        s.line(a, b, EDGE, 1.2)
    if ring_lines:                     # its rings drawn on its front half
        for r, z in (prof[0], prof[-1]):
            if r < 1e-6:
                continue
            for i in range(n):
                a, b = ang[i], ang[i + 1]
                m = (a + b) / 2
                if math.cos(m) + math.sin(m) > -0.05:
                    s.line((cx + r * math.cos(a), cy + r * math.sin(a), z),
                           (cx + r * math.cos(b), cy + r * math.sin(b), z),
                           EDGE, 1.2)


def _tower(kind: str) -> Scene:
    """A round tower: its round wall and its roof — a cone, a bell, a dome,
    an eight-sided spire."""
    s = Scene()
    R, H, E = 1.0, 1.5, 1.15
    n = 8 if kind == "t_oct" else 36
    edge = EDGE if kind == "t_oct" else 0
    _revolve(s, [(R, 0.0), (R, H)], n, edge)
    if kind in ("t_cone", "t_oct"):
        prof = [(E, H), (0.0, H + 1.9)]
    elif kind == "t_bell":
        prof = [(E * (1 - t) ** 1.7, H + 1.6 * t)
                for t in [i / 10 for i in range(11)]]
    else:  # dome
        prof = [(E * math.cos(t * math.pi / 2), H + E * math.sin(
            t * math.pi / 2)) for t in [i / 10 for i in range(11)]]
    _revolve(s, prof, n, edge if kind == "t_oct" else 45)
    if kind != "t_dome":
        s.line((0, 0, prof[-1][1]), (0, 0, prof[-1][1] + 0.35), EDGE, 1.2)
    return s


def _profile_roof(kind: str) -> Scene:
    """A profile roof (roofprofile.py): its true section, from the preset,
    pulled along the building — its glass faint, its end face shown."""
    from . import roofprofile as RPF
    bend = []
    if kind == "profile":
        prof, rep, cov = RPF.DEFAULT, 1, ["solid", "solid"]
    elif kind[2:] in RPF.CURVED:
        prof, rep, cov, bend = RPF.CURVED[kind[2:]]
    else:
        prof, rep, cov = RPF.PRESETS[kind[2:]]
    s = Scene()
    L, D, H = 3.6, 2.6, 1.0                  # across, along, the walls
    bw = L / rep
    k = bw / 10.0                            # the section's metres: a
    #                                          10 m bay
    segs = []                                # [(pts (x, z), glass)]
    for b in range(rep):
        for i in range(len(prof) - 1):
            a = (float(prof[i][0]) * 10.0, float(prof[i][1]))
            c = (float(prof[i + 1][0]) * 10.0, float(prof[i + 1][1]))
            kb = float(bend[i]) if i < len(bend) else 0.0
            q = ([RPF.arc_point(a, c, kb, j / 10) for j in range(11)]
                 if abs(kb) > 1e-6 else [a, c])
            g = (cov[i] if i < len(cov) else "solid") != "solid"
            segs.append(([(b * bw + x * k, H + z * k) for x, z in q], g))
    zmax = max(z for q, _g in segs for _x, z in q)
    if zmax - H > 1.6:                       # (a tall one kept in the card)
        f = 1.6 / (zmax - H)
        segs = [([(x, H + (z - H) * f) for x, z in q], g) for q, g in segs]
    s.box(0, 0, 0, L, D, H, (40, RIGHT - 18, LEFT - 12))
    for q, g in segs:                        # the roof's faces, along y
        for m in range(len(q) - 1):
            (x0, z0), (x1, z1) = q[m], q[m + 1]
            nrm = (-(z1 - z0), 0.0, x1 - x0)
            if nrm[2] < 0 or (abs(nrm[2]) < 1e-9 and nrm[0] < 0):
                nrm = (-nrm[0], 0.0, -nrm[2])
            s.face([(x0, 0, z0), (x1, 0, z1), (x1, D, z1), (x0, D, z0)],
                   _tone(nrm, g), EDGE if len(q) == 2 else 0, 1.0)
            if g:                            # glass: its mullions
                for t in (0.33, 0.66):
                    s.line((x0, D * t, z0), (x1, D * t, z1), 110, 0.6)
    end = [(x, D, z) for q, _g in segs for x, z in q]
    s.face([(0, D, H)] + end + [(L, D, H)], LEFT, EDGE, 1.2)
    return s


def _roof_lt() -> Scene:
    """An L plan under two gables: the long wing's ridge along x, the
    wing towards the viewer's along y, meeting it in two valleys."""
    s = Scene()
    H, r = 1.1, 0.55                           # (lower: its back slope
    hw = 0.7                                   # seen, not edge-on)
    # the walls, one L: only its outer faces seen (a box per wing drew the
    # line where they meet across the picture)
    s.face([(3.0, 0, 0), (3.0, 3.0, 0), (3.0, 3.0, H), (3.0, 0, H)],
           RIGHT - 18)
    s.face([(1.6, 3.0, 0), (3.0, 3.0, 0), (3.0, 3.0, H), (1.6, 3.0, H)],
           LEFT - 12)
    s.face([(0, 2 * hw, 0), (1.6, 2 * hw, 0), (1.6, 2 * hw, H),
            (0, 2 * hw, H)], LEFT - 12)
    s.line((1.6, 2 * hw, 0), (1.6, 3.0, 0), EDGE, 1.3)
    R, x2 = H + r, 1.6 + hw                    # the ridges' height; x of
    #                                            the second ridge
    # the long wing's back slope, then its front one, cut by the valleys
    s.face([(0, 0, H), (3.0, 0, H), (3.0, hw, R), (0, hw, R)], TOP - 45)
    s.face([(0, hw, R), (x2, hw, R), (1.6, 2 * hw, H), (0, 2 * hw, H)], TOP)
    s.face([(x2, hw, R), (3.0, hw, R), (3.0, 2 * hw, H)], TOP)
    s.face([(3.0, 0, H), (3.0, hw, R), (3.0, 2 * hw, H)], RIGHT - 18)
    # the second wing's two slopes, from the valleys to its gable
    s.face([(1.6, 3.0, H), (x2, 3.0, R), (x2, hw, R), (1.6, 2 * hw, H)],
           TOP - 25)
    s.face([(x2, hw, R), (x2, 3.0, R), (3.0, 3.0, H), (3.0, 2 * hw, H)],
           RIGHT + 12)
    s.face([(1.6, 3.0, H), (3.0, 3.0, H), (x2, 3.0, R)], LEFT, EDGE, 1.2)
    return s


def _canopy(cov: str) -> Scene:
    """A canopy off a wall: the wall, its cover — a slab, glass on tie
    rods, metal on knee braces, slats."""
    s = Scene()
    L, H, P = 3.0, 2.4, 1.4                  # the wall; how far it reaches
    zc = 1.7
    s.box(0, -0.25, 0, L, 0.25, H, (40, RIGHT - 18, LEFT - 12))
    s.face([(0.9, 0, 0), (2.1, 0, 0), (2.1, 0, 1.4), (0.9, 0, 1.4)],
           20, 140, 0.8)                     # its door under
    if cov == "slab":
        s.box(0, 0, zc, L, P, 0.16)
    elif cov == "glass":
        s.face([(0, 0, zc), (L, 0, zc), (L, P, zc - 0.1), (0, P, zc - 0.1)],
               40, EDGE, 1.2)
        for x in (0.15, L - 0.15):
            s.line((x, 0, zc + 0.6), (x, P, zc - 0.08), EDGE, 1.0)
        for x in (1.0, 2.0):
            s.line((x, 0, zc), (x, P, zc - 0.1), 110, 0.6)
    elif cov == "metal":
        s.box(0, 0, zc, L, P, 0.06)
        for x in (0.2, L - 0.2):
            s.line((x, 0, zc - 0.6), (x, P * 0.7, zc), EDGE, 1.1)
        for i in range(1, 8):
            s.line((i * L / 8, 0, zc + 0.06), (i * L / 8, P, zc + 0.06),
                   100, 0.5)
    else:  # slats
        s.box(0, P - 0.1, zc - 0.05, L, 0.1, 0.16)
        for i in range(8):
            s.box(0.1 + i * (L - 0.25) / 7, 0, zc + 0.11, 0.06, P, 0.1)
    return s


def _layers_of(name):
    from . import library as LB
    return getattr(LB, name)


ISO.update({
    "slab_tiles": _draw(lambda: _layered(_layers_of("SLAB_TILES"), "tiles")),
    "slab_timber": _draw(lambda: _layered(_layers_of("SLAB_TIMBER"),
                                          "boards")),
    "slab_roof": _draw(lambda: _layered(_layers_of("SLAB_ROOF"), "roof")),
    "slab_ceiling": _draw(_ceiling_iso),
    "slab_block": _draw(_block_iso),
    "slab_pergola": _draw(_pergola_iso),
    **{"roof_" + k: _draw(lambda k=k: _tower(k))
       for k in ("t_cone", "t_bell", "t_dome", "t_oct")},
    **{"roof_" + k: _draw(lambda k=k: _profile_roof(k))
       for k in ("profile", "p_bays", "p_saw", "p_monitor", "p_bfly",
                 "p_vault", "p_segment", "p_csaw")},
    "roof_lt": _draw(_roof_lt),
    **{"canopy_" + c: _draw(lambda c=c: _canopy(c))
       for c in ("slab", "glass", "metal", "slats")},
})


# ---- 12/12/2026: the rest in 3D (his list of 11/12: raised floors, columns
# — orders and sections —, beams' sections, railings, framed walls; the L
# roof drawn again) ------------------------------------------------------------
def _col_section_iso(what) -> Scene:
    """A shaped column (sectionlib: an L, a T, a cross, a steel table's
    one) standing on its floor: its true outline, swept up."""
    from . import library as LB
    from . import sectionshape as SS
    prof = LB.column_prof(what)
    pts = SS.fine(prof)
    x0, y0, x1, y1 = SS.box(prof)
    k = 0.9 / max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s = Scene()
    s.face([(-0.8, -0.8, 0), (0.8, -0.8, 0), (0.8, 0.8, 0),
            (-0.8, 0.8, 0)], 18, 90, 0.8)
    # (the plan's y is the card's −y: the section as the 2D card read it)
    base = [((x - cx) * k, -(y - cy) * k, 0.0) for x, y in pts]
    s.prism(base, (0.0, 0.0, 0.6))
    return s


def _beam_section_iso(sec, w, h, tf, tw) -> Scene:
    """A shaped beam (beamshape's bands: L, T, inverted T, I, U): a piece
    of it, its section on the near end, turned towards the viewer."""
    from . import beamshape as BS
    e = {"sec": sec, "w": w, "h": h, "tf": tf, "tw": tw}
    bands = BS.bands(e)

    def z(a):
        return a[1] if a[0] == "b" else h - a[1]
    bands = sorted(bands, key=lambda b: z(b[2]))
    right = []                         # up its right side, down its left
    left = []
    for lo, hi, zl, zh in bands:
        right += [(hi, z(zl)), (hi, z(zh))]
        left += [(lo, z(zl)), (lo, z(zh))]
    outline = right + list(reversed(left))
    clean = []
    for q in outline:
        if not clean or math.dist(clean[-1], q) > 1e-6:
            clean.append(q)
    if math.dist(clean[0], clean[-1]) < 1e-6:
        clean.pop()
    s = Scene()
    # a piece of it alone, its section on the near end (with its columns
    # the section was lost among them)
    L, f = 1.6, 1.0
    base = [(0.0, u * f, v * f) for u, v in clean]
    s.prism(base, (L, 0.0, 0.0))
    return s.turn(30)


def _col_order_iso(sec, cbase, ccap) -> Scene:
    """A column of an order (column_orders): its base and capital turned
    round a short shaft (square ones: four-sided), a ring at each step."""
    from . import column_orders as CO
    half = CO.elevation(cbase, ccap, 1.9)
    sq = sec != "round"
    n = 4 if sq else 36
    f = math.sqrt(2.0) if sq else 1.0
    prof = []
    for u, zz in half:
        q = ((0.5 + u) * f, zz)
        if not prof or math.dist(prof[-1], q) > 1e-6:
            prof.append(q)
    s = Scene()
    _revolve(s, prof, n, EDGE if sq else 0, ring_lines=not sq)
    if not sq:                         # the steps of its mouldings
        ang = [2 * math.pi * i / n + math.pi / n for i in range(n + 1)]
        for r, zz in prof[1:-1]:
            for i in range(n):
                a, b = ang[i], ang[i + 1]
                m = (a + b) / 2
                if math.cos(m) + math.sin(m) > 0.1:
                    s.line((r * math.cos(a), r * math.sin(a), zz),
                           (r * math.cos(b), r * math.sin(b), zz), 120, 0.6)
    r, zz = prof[-1]                   # its top, closed (it read a tube)
    ang = [2 * math.pi * i / n + math.pi / n for i in range(n)]
    s.face([(r * math.cos(a), r * math.sin(a), zz) for a in ang], TOP,
           EDGE, 1.2)
    return s


def _raised_iso(h: float, dim: bool = False) -> Scene:
    """A RAISED FLOOR (#32): the house's floor ``h`` over the ground on its
    foundation walls (drawn taller, so 15 to 90 cm tell apart), a step or
    two at its door, the ground's hatch in front."""
    s = Scene()
    L, W = 3.0, 2.0
    hz = 0.0 if h <= 0 else 0.12 + h * 1.1
    for i in range(9):                         # the ground, hatched
        x = -0.5 + i * 0.5
        s.line((x, W + 0.7, 0), (x + 0.25, W + 0.95, 0), 110, 0.7)
    s.line((-0.6, W + 0.6, 0), (L + 0.6, W + 0.6, 0), 150, 0.8)
    s.line((L + 0.6, -0.6, 0), (L + 0.6, W + 0.6, 0), 150, 0.8)
    if hz > 0:                                 # the foundation walls
        s.box(0, 0, 0, L, W, hz, (TOP, RIGHT - 6, LEFT + 6))
    s.box(-0.04, -0.04, hz, L + 0.08, W + 0.08, 0.12)        # the floor
    s.box(0, 0, hz + 0.12, L, W, 0.85, (50, RIGHT - 25, LEFT - 18))
    # its door on the front, and the steps up to it
    s.face([(1.2, W, hz + 0.12), (1.8, W, hz + 0.12), (1.8, W, hz + 0.85),
            (1.2, W, hz + 0.85)], 30, 170, 0.8)
    steps = int(round(hz / 0.2))
    for i in range(steps):
        d = (steps - i) * 0.22
        s.box(1.1, W, i * hz / steps, 0.8, d, hz / steps,
              (TOP - 10, RIGHT - 10, LEFT))
    if dim:                                    # its height's arrow
        x, y = L + 0.35, W
        s.line((x, y, 0), (x, y, hz), EDGE, 1.3)
        for zz, sg in ((0, 1), (hz, -1)):
            s.line((x, y, zz), (x - 0.08, y, zz + 0.18 * sg), EDGE, 1.3)
            s.line((x, y, zz), (x + 0.08, y, zz + 0.18 * sg), EDGE, 1.3)
    return s


def _guard_iso(kind: str) -> Scene:
    """A low wall / railing along the edge of its floor."""
    s = Scene()
    L, D, t = 3.0, 1.4, 0.12
    y = D - t                                  # its line, near the edge
    if kind == "boundary":                     # on the ground
        for i in range(8):
            x = i * 0.45
            s.line((x, D + 0.25, 0), (x + 0.2, D + 0.45, 0), 100, 0.6)
    else:
        s.box(-0.2, 0, -0.18, L + 0.4, D, 0.18, (55, RIGHT - 20, LEFT - 15))
    if kind == "wall":
        s.box(0, y, 0, L, t, 0.95)
        s.box(-0.04, y - 0.04, 0.95, L + 0.08, t + 0.08, 0.07)
        return s
    if kind == "boundary":
        H = 1.6
        s.box(0, y, 0, 1.75, t, H)                         # the wall
        for x in (0.0, 1.75, 2.85):                        # the piers
            s.box(x - 0.04 if x else -0.08, y - 0.06, 0, 0.24, t + 0.12,
                  H + 0.25)
        s.box(-0.08, y - 0.04, H, 1.9, t + 0.08, 0.06)     # its coping
        gx0, gx1 = 2.0, 2.85                               # the gate
        s.line((gx0, y + t, 0.05), (gx1, y + t, 0.05), EDGE, 1.1)
        s.line((gx0, y + t, H), (gx1, y + t, H), EDGE, 1.1)
        for i in range(6):
            x = gx0 + i * (gx1 - gx0) / 5
            s.line((x, y + t, 0.05), (x, y + t, H), EDGE, 1.0)
        return s
    z0 = 0.0
    if kind == "wallrail":
        s.box(0, y, 0, L, t, 0.45)
        z0 = 0.45
    H = 1.0
    if kind == "glass":
        s.box(0, y + 0.02, 0, L, 0.08, 0.1)                 # its channel
        s.face([(0, y + 0.06, 0.1), (L, y + 0.06, 0.1), (L, y + 0.06, H),
                (0, y + 0.06, H)], 30, EDGE, 1.0)
        for x in (1.0, 2.0):                                # the joints
            s.line((x, y + 0.06, 0.1), (x, y + 0.06, H), 120, 0.6)
        s.box(-0.02, y + 0.03, H, L + 0.04, 0.06, 0.05)     # the rail
        return s
    for x in (0.0, L / 2 - 0.03, L - 0.06):                # its posts
        s.box(x, y + 0.03, z0, 0.06, 0.06, H - z0)
    s.box(-0.04, y + 0.01, H, L + 0.08, 0.1, 0.05)          # the rail
    s.line((0, y + 0.06, z0 + 0.08), (L, y + 0.06, z0 + 0.08), EDGE, 0.9)
    for i in range(1, 16):                                 # the bars
        x = i * L / 16
        if abs(x - L / 2) < 0.06:
            continue
        s.line((x, y + 0.06, z0 + 0.08), (x, y + 0.06, H), EDGE, 0.8)
    return s


def _grid_rows(model: str):
    """A grid wall's rows, top to bottom, as the 2D card had them: (top,
    bottom, fill) in parts of its height."""
    if model == "industrial":
        return [(0, .55, "glass"), (.55, .76, "awning"), (.76, 1, "panel")]
    if model == "office":
        return [(0, .67, "glass"), (.67, 1, "panel")]
    if model in ("storefront", "partition"):
        return [(0, .25, "glass"), (.25, 1, "glass")]
    if model == "living":
        return [(0, 1, "glass")]
    if model == "vent":
        return [(0, .37, "louvre"), (.37, .76, "glass"), (.76, 1, "glass")]
    if model == "jali":
        return [(0, .76, "pattern"), (.76, 1, "panel")]
    return [(0, .49, "glass"), (.49, 1, "glass")]


def _grid_wall_iso(model: str) -> Scene:
    """A grid wall: two columns and the beam over them, the frame between
    — its panes glass, panels, louvres, a cobogó, a door — in 3D."""
    s = Scene()
    L, H, c, b = 3.0, 2.2, 0.28, 0.3
    s.box(0, 0, 0, c, 0.3, H)                          # the columns
    s.box(L - c, 0, 0, c, 0.3, H)
    s.box(0, 0, H, L, 0.3, b)                          # the beam
    x0, x1, yf = c, L - c, 0.2                         # the frame's plane
    cols = 5 if model.startswith("staggered") else 3
    xs = [x0 + (x1 - x0) * i / cols for i in range(cols + 1)]

    def Z(t):
        return H * (1 - t)

    def pane(a, bb, t0, t1, fill):
        q = [(a, yf, Z(t1)), (bb, yf, Z(t1)), (bb, yf, Z(t0)), (a, yf, Z(t0))]
        if fill == "panel":
            s.face(q, 80, 0)
        elif fill == "pattern":
            s.face(q, 55, 0)
            n = max(2, int((bb - a) / 0.16))
            d = (bb - a) / n
            zc = Z(t0) - d / 2
            while zc - d / 2 >= Z(t1) - 1e-6:
                for k in range(n):
                    xc = a + d * (k + 0.5)
                    s.face([(xc + d * .3 * math.cos(u * math.pi / 4), yf + .001,
                             zc + d * .3 * math.sin(u * math.pi / 4))
                            for u in range(8)], 8, 0)
                zc -= d
        else:
            s.face(q, 26, 0)
        if fill == "awning":                           # hinged at its top
            m = (a + bb) / 2
            s.line((a + .05, yf, Z(t0) - .05), (m, yf, Z(t1) + .05), 150, .7)
            s.line((bb - .05, yf, Z(t0) - .05), (m, yf, Z(t1) + .05), 150, .7)
        if fill == "louvre":
            for k in range(1, 6):
                zz = Z(t0) - (Z(t0) - Z(t1)) * k / 6
                s.line((a + .04, yf, zz), (bb - .04, yf, zz), 150, .7)

    def bar(p, q):
        s.line(p, q, EDGE, 1.5)
    if model.startswith("staggered"):
        panels = model.endswith("panels")
        for i, (a, bb) in enumerate(zip(xs, xs[1:])):
            t = (0.76 if panels else 0.64) if i % 2 == 0 else \
                (0.88 if panels else 0.37)
            pane(a, bb, 0, t, "glass")
            pane(a, bb, t, 1, "panel" if panels else "glass")
            bar((a, yf, Z(t)), (bb, yf, Z(t)))
        for x in xs:
            bar((x, yf, 0), (x, yf, H))
    else:
        rows = _grid_rows(model)
        for a, bb in zip(xs, xs[1:]):
            for t0, t1, fill in rows:
                pane(a, bb, t0, t1, fill)
        for x in xs:
            if model == "vent" and x not in (xs[0], xs[-1]):
                bar((x, yf, Z(0)), (x, yf, Z(.37)))
                bar((x, yf, Z(.76)), (x, yf, Z(1)))
            else:
                bar((x, yf, 0), (x, yf, H))
        for _t0, t1, _f in rows[:-1]:
            bar((x0, yf, Z(t1)), (x1, yf, Z(t1)))
        if model in ("storefront", "partition", "living"):
            a, bb = xs[1] + .07, xs[2] - .07           # the door
            top = Z(.04) if model == "living" else Z(.3)
            for p, q in (((a, yf, 0), (a, yf, top)), ((bb, yf, 0), (bb, yf,
                         top)), ((a, yf, top), (bb, yf, top))):
                s.line(p, q, EDGE, 1.1)
            if model == "storefront":
                m = (a + bb) / 2
                s.line((m, yf, 0), (m, yf, top), EDGE, 0.9)
    bar((x0, yf, 0), (x1, yf, 0))
    bar((x0, yf, H), (x1, yf, H))
    return s.turn(-28)


def _curtain_iso() -> Scene:
    """A curtain wall: the corner of a glass building, two floors, its
    mullions, a band at each floor."""
    s = Scene()
    L, W, H = 3.0, 2.0, 2.6
    fz = (0.0, H / 2, H)
    s.box(0, 0, 0, L, W, H, (22, 28, 24))              # the glass
    for zz in fz:                                      # the floors' bands
        s.box(-0.02, -0.02, zz - 0.07, L + 0.04, W + 0.04, 0.14,
              (TOP, RIGHT + 15, LEFT + 20))
    for i in range(1, 5):                              # the mullions
        x = i * L / 5
        s.line((x, W + .02, 0.07), (x, W + .02, H - .07), EDGE, 1.2)
    for i in range(1, 4):
        y = i * W / 4
        s.line((L + .02, y, 0.07), (L + .02, y, H - .07), EDGE, 1.2)
    s.line((L + .02, W + .02, 0), (L + .02, W + .02, H), EDGE, 1.6)
    return s


def _roof_l_iso() -> Scene:
    """An L house under two gables (12/12: drawn again, the first one read
    as a box): the long wing along x, its gable on the right; the wing
    coming out towards the viewer, its own gable in front, two valleys
    where its roof meets the long one."""
    s = Scene()
    H, r, hw = 1.0, 0.55, 0.65
    W2 = 2 * hw
    R = H + r
    a, bx = 1.25, 1.25 + W2             # the wing, across x
    m = (a + bx) / 2                    # its ridge
    Y = 3.0                             # its gable's line
    o = 0.12                            # the eaves past the walls
    walls = [
        [(3.0, 0, 0), (3.0, W2, 0), (3.0, W2, H), (3.0, 0, H)],
        [(0, W2, 0), (a, W2, 0), (a, W2, H), (0, W2, H)],
        [(bx, W2, 0), (3.0, W2, 0), (3.0, W2, H), (bx, W2, H)],
        [(bx, W2, 0), (bx, Y, 0), (bx, Y, H), (bx, W2, H)],
        [(a, Y, 0), (bx, Y, 0), (bx, Y, H), (a, Y, H)],
        [(3.0, 0, H), (3.0, W2, H), (3.0, hw, R)],          # its gables
        [(a, Y, H), (bx, Y, H), (m, Y, R)],
    ]
    s.solid(walls, shade=0.8)
    k = r / hw                          # the eaves dropped by the overhang
    e = H - o * k
    roof = [
        [(-o, -o, e), (3 + o, -o, e), (3 + o, hw, R), (-o, hw, R)],
        [(-o, hw, R), (m, hw, R), (a - o, W2 + o, e), (-o, W2 + o, e)],
        [(m, hw, R), (3 + o, hw, R), (3 + o, W2 + o, e), (bx + o, W2 + o,
                                                         e)],
        [(a - o, W2 + o, e), (m, hw, R), (m, Y + o, R),
         (a - o, Y + o, e)],
        [(m, hw, R), (bx + o, W2 + o, e), (bx + o, Y + o, e),
         (m, Y + o, R)],
    ]
    s.solid(roof, cull=False)
    return s


ISO.update({
    **{f"raised_{k}": _draw(lambda h=h: _raised_iso(h))
       for k, h in (("0", 0.0), ("15", 0.15), ("30", 0.30), ("45", 0.45),
                    ("60", 0.60), ("90", 0.90))},
    "raised_more": _draw(lambda: _raised_iso(0.6, dim=True)),
    **{"guard_" + k: _draw(lambda k=k: _guard_iso(k))
       for k in ("wall", "wallrail", "glass", "steel", "boundary")},
    **{"wall_grid_" + k: _draw(lambda k=k: _grid_wall_iso(k))
       for k in ("industrial", "full", "office", "storefront", "living",
                 "partition", "vent", "jali", "staggered",
                 "staggered_panels")},
    "wall_curtain": _draw(_curtain_iso),
    "roof_lt": _draw(_roof_l_iso),
})


def _drape_iso(kind: str) -> Scene:
    """A window and what hangs before it — the very shapes of drapery.py,
    few folds (a card is small)."""
    from . import drapery as D
    s = Scene()
    # the window: its frame and its glass, on the wall's face
    W2, SILL, HEAD, TOP_Z = 2.9, 0.65, 1.80, 2.10
    x0, x1 = 0.55, W2 - 0.55
    s.face([(x0, 0, SILL), (x1, 0, SILL), (x1, 0, HEAD), (x0, 0, HEAD)],
           30, EDGE, 1.4)
    s.line(((x0 + x1) / 2, 0, SILL), ((x0 + x1) / 2, 0, HEAD), DETAIL, 1.1)

    def cloth(a, b, t, width, alpha):
        pts = D.path(abs(b - a), width, max(2, round(width / 0.42)), 8, 3)
        way = 1.0 if b > a else -1.0
        P = [(a + way * q, t + d * 0.9) for q, d in pts]
        for (ax, ay), (bx, by) in sorted(zip(P, P[1:]),
                                         key=lambda e: e[0][1] + e[1][1]):
            L = math.hypot(bx - ax, by - ay) or 1.0
            lit = 0.45 + 0.55 * abs(bx - ax) / L
            s.face([(ax, ay, 0.04), (bx, by, 0.04), (bx, by, TOP_Z),
                    (ax, ay, TOP_Z)], int(alpha * lit), 0)
        for z in (0.04, TOP_Z):
            for q, r in zip(P, P[1:]):
                s.line((*q, z), (*r, z), EDGE, 1.0)
        for q in (P[0], P[-1]):
            s.line((*q, 0.04), (*q, TOP_Z), EDGE, 1.0)
    if kind == "roller":
        z = 1.10
        s.box(x0 - 0.08, 0.04, HEAD - 0.02, x1 - x0 + 0.16, 0.12, 0.12)
        s.face([(x0 - 0.03, 0.10, z), (x1 + 0.03, 0.10, z),
                (x1 + 0.03, 0.10, HEAD), (x0 - 0.03, 0.10, HEAD)], TOP)
        s.box(x0 - 0.03, 0.08, z - 0.05, x1 - x0 + 0.06, 0.05, 0.05)
        s.line((x1 + 0.04, 0.14, HEAD), (x1 + 0.04, 0.14, 0.95), EDGE, 1.2)
        return s
    if kind == "double":
        cloth(0.0, W2, 0.10, W2 * 1.35, 60)
        cloth(0.0, 0.66, 0.34, 1.9, 190)
        cloth(W2, W2 - 0.66, 0.34, 1.9, 190)
        s.box(-0.05, 0.06, TOP_Z, W2 + 0.1, 0.06, 0.05)
        s.box(-0.05, 0.31, TOP_Z, W2 + 0.1, 0.06, 0.05)
        return s
    if kind in ("sheer", "blackout"):
        cloth(0.0, W2, 0.16, W2 * 1.45, 62 if kind == "sheer" else 225)
        s.box(-0.05, 0.13, TOP_Z, W2 + 0.1, 0.06, 0.05)
        return s
    if kind == "cafe":
        top = (SILL + HEAD) / 2 + 0.05
        TOP_Z = top - 0.08
        for k in range(8):
            q = x0 + 0.06 + k * (x1 - x0 - 0.16) / 7
            s.box(q, 0.10, TOP_Z, 0.05, 0.05, 0.10)
        cloth(x0 - 0.02, x1 + 0.02, 0.12, (x1 - x0) * 1.4, 175)
        s.cylinder_s(x0 - 0.12, x1 + 0.12, 0.12, top, 0.022)
        return s
    if kind == "tied":
        for a, way in ((0.0, 1.0), (W2, -1.0)):
            _tied_iso(s, a, way, W2 / 2, TOP_Z)
        s.cylinder_s(-0.12, W2 + 0.12, 0.16, TOP_Z + 0.04, 0.028)
        return s
    cloth(0.0, 0.90, 0.16, 2.1, 165)
    cloth(W2, W2 - 0.90, 0.16, 2.1, 165)
    if kind == "boxed":
        s.box(-0.12, 0.0, TOP_Z - 0.14, W2 + 0.24, 0.36, 0.30)
        return s
    s.box(-0.05, 0.13, TOP_Z, W2 + 0.1, 0.06, 0.05)
    return s


def _tied_iso(s, a: float, way: float, W: float, top: float) -> None:
    """One leaf drawn to its side by a tie (the sides of its folds)."""
    tie, low = 0.95, 0.04
    rows = []
    for k in range(9):
        u = 1.0 - k / 8
        rows.append((tie + (top - tie) * u, 0.20 + (W - 0.20) * u ** 0.55))
    rows += [(tie - 0.35, 0.34), (low, 0.42)]
    n = 7
    for (za, wa), (zb, wb) in zip(rows, rows[1:]):
        for k in range(n):
            f, g = k / n, (k + 1) / n
            s.face([(a + way * wa * f, 0.16, za), (a + way * wa * g, 0.16, za),
                    (a + way * wb * g, 0.16, zb),
                    (a + way * wb * f, 0.16, zb)], 190 if k % 2 else 120, 0)
    for k in range(n + 1):
        for (za, wa), (zb, wb) in zip(rows, rows[1:]):
            s.line((a + way * wa * k / n, 0.16, za),
                   (a + way * wb * k / n, 0.16, zb),
                   EDGE if k in (0, n) else DETAIL, 1.0)
    s.box(min(a, a + way * 0.24) - 0.01, 0.13, tie - 0.05, 0.26, 0.07, 0.10)


def _heading_iso(kind: str) -> Scene:
    """A heading close by: four or five pleats of the cloth, its true
    outlines (draperods.heading), and the rod that holds it."""
    from . import draperods as H
    from . import drapery as D
    s = Scene()
    W, n, zt = 1.15, 4, 0.62
    body = D.path(W, W * 1.75, n, H.SEGS, 2)
    k = 1.5                              # (a card is small: deeper pleats)
    rows = [(0.62 - (0.62 - z) * 1.2, [(q, t * k) for q, t in p])
            for z, p in H.heading(kind, body, zt, 0.22)]
    rows.append((0.0, rows[-1][1]))
    on_rod = kind in H.ON_ROD or kind == "pinch"
    zr = zt + {"eyelet": -0.07, "pocket": -0.045, "tab": 0.12}.get(
        kind, 0.075)
    if on_rod and kind != "pocket":
        s.cylinder_s(-0.14, W + 0.14, 0.0, zr, 0.024)
    if kind == "tab":
        for m in range(n):
            q = body[m * H.SEGS + 3][0] - 0.035
            s.box(q, -0.035, zt - 0.01, 0.07, 0.07, 0.165)
    order = []
    for (za, a), (zb, b) in zip(rows, rows[1:]):
        for i in range(len(a) - 1):
            dt = abs((a[i + 1][1] - a[i][1]) + (b[i + 1][1] - b[i][1]))
            ds = abs((a[i + 1][0] - a[i][0]) + (b[i + 1][0] - b[i][0]))
            lit = 0.30 + 0.70 * ds / (math.hypot(ds, dt) or 1.0)
            order.append((a[i][1] + b[i][1], [
                (*a[i], za), (*a[i + 1], za), (*b[i + 1], zb),
                (*b[i], zb)], lit))
    for _d, loop, lit in sorted(order, key=lambda e: e[0]):
        s.face(loop, int(200 * lit), 0)
    for z, p in (rows[0], rows[-1]):
        for q, r in zip(p, p[1:]):
            s.line((*q, z), (*r, z), EDGE, 1.3)
    for i in range(0, len(body), 3):     # crests, hollows, between
        if i % 6 == 3 or i in (0, len(body) - 1):
            for (za, a), (zb, b) in zip(rows, rows[1:]):
                s.line((*a[i], za), (*b[i], zb),
                       EDGE if i % 12 == 3 or i in (0, len(body) - 1)
                       else DETAIL, 1.1)
    if kind == "pinch":
        for m in range(n):
            q0, q1 = body[m * H.SEGS][0], body[(m + 1) * H.SEGS][0]
            q = q0 + (q1 - q0) * 0.30
            s.ring(q, 0.0, zr - 0.01, 0.045)
    if kind == "eyelet":
        for m in range(n * 2):
            q = body[m * H.SEGS // 2][0]
            if m:
                s.ring(q, 0.02, zr, 0.042)
    if kind == "pocket":
        s.cylinder_s(-0.16, 0.0, 0.0, zr, 0.024)
        s.cylinder_s(W, W + 0.16, 0.0, zr, 0.024)
    if not on_rod:
        s.box(-0.08, -0.03, zt + 0.005, W + 0.16, 0.06, 0.04)
    return s


def _blind_iso(kind: str) -> Scene:
    """A window and its blind (blinds.py), few slats: a card is small."""
    s = Scene()
    W, LOW, HIGH = 1.9, 0.0, 1.75
    if kind not in ("vertical", "panel", "shutters"):
        s.face([(0.05, 0, LOW), (W - 0.05, 0, LOW), (W - 0.05, 0, HIGH),
                (0.05, 0, HIGH)], 30, EDGE, 1.3)
        s.line((W / 2, 0, LOW), (W / 2, 0, HIGH), DETAIL, 1.1)
    if kind in ("venetian", "alu"):
        n, low, d = (6, 0.50, 0.15) if kind == "venetian" else (11, 0.42,
                                                                0.08)
        step = (HIGH - 0.12 - low) / n
        s.box(0.0, 0.0, low - 0.09, W, d, 0.07)
        for i in range(n):
            z = low + step * (i + 0.5)
            if kind == "venetian":
                s.box(0.0, 0.0, z, W, d, 0.03)
            else:                      # (thin: a gap under each)
                s.face([(0, d, z - 0.02), (W, d, z - 0.02),
                        (W, d, z + step * 0.42 - 0.02),
                        (0, d, z + step * 0.42 - 0.02)], 225, EDGE, 0.7)
        for x in (0.32, W - 0.32):
            if kind == "venetian":
                s.face([(x - 0.05, d + 0.01, low), (x + 0.05, d + 0.01, low),
                        (x + 0.05, d + 0.01, HIGH), (x - 0.05, d + 0.01,
                                                     HIGH)], 235, EDGE, 1.0)
            else:
                s.line((x, d, low), (x, d, HIGH), EDGE, 1.1)
        s.box(-0.03, -0.02, HIGH - 0.06, W + 0.06, d + 0.06, 0.16)
        return s
    if kind == "dual":
        low, n = 0.40, 7
        step = (HIGH - low) / n
        for i in range(n):
            for a, b, tone in ((0.0, 0.58, 215), (0.58, 1.0, 60)):
                s.face([(0, 0.1, low + step * (i + a)),
                        (W, 0.1, low + step * (i + a)),
                        (W, 0.1, low + step * (i + b)),
                        (0, 0.1, low + step * (i + b))], tone, EDGE, 0.8)
        s.box(0.0, 0.07, low - 0.06, W, 0.06, 0.06)
        s.box(-0.04, 0.0, HIGH, W + 0.08, 0.18, 0.15)
        return s
    if kind == "roman":
        s.box(-0.02, 0.02, HIGH, W + 0.04, 0.10, 0.07)
        s.face([(0, 0.06, 0.92), (W, 0.06, 0.92), (W, 0.06, HIGH),
                (0, 0.06, HIGH)], 150, EDGE, 1.2)
        s.line((0, 0.06, 1.36), (W, 0.06, 1.36), EDGE, 1.0)
        for j in range(2, -1, -1):           # its folds, the lower behind
            d, z = 0.10 + 0.06 * (2 - j), 0.95 - 0.10 * j
            s.face([(0, 0.06, z), (W, 0.06, z), (W, d, z - 0.14),
                    (0, d, z - 0.14)], 225, EDGE, 1.0)
            s.face([(0, d, z - 0.30), (W, d, z - 0.30), (W, d, z - 0.14),
                    (0, d, z - 0.14)], 130, EDGE, 1.2)
            s.face([(W, 0.06, z), (W, d, z - 0.14), (W, d, z - 0.30)], 90,
                   EDGE, 1.0)
        return s
    if kind == "honeycomb":
        low, n, d = 0.48, 11, 0.07
        step = (HIGH - low) / n
        for i in range(n):
            z = low + i * step
            s.face([(0, 0.05, z), (W, 0.05, z), (W, 0.05 + d, z + step / 2),
                    (0, 0.05 + d, z + step / 2)], 95, EDGE, 0.8)
            s.face([(0, 0.05 + d, z + step / 2), (W, 0.05 + d, z + step / 2),
                    (W, 0.05, z + step), (0, 0.05, z + step)], 210, EDGE,
                   0.8)
            s.face([(W, 0.05, z), (W, 0.05 + d, z + step / 2),
                    (W, 0.05, z + step), (W, 0.05 - d, z + step / 2)], 120,
                   EDGE, 0.8)
        s.box(0.0, -0.02, low - 0.08, W, 0.14, 0.08)
        s.box(0.0, -0.02, HIGH, W, 0.14, 0.09)
        return s
    if kind == "vertical":
        n = 8
        step = W / n
        for i in range(n):
            x = step * (i + 0.5)
            a, b = (x - 0.10, 0.20), (x + 0.10, 0.02)
            s.face([(*a, 0.0), (*b, 0.0), (*b, HIGH), (*a, HIGH)],
                   190 if i % 2 else 140, EDGE, 1.1)
            s.line((*a, 0.12), (*b, 0.12), DETAIL, 0.9)
            if i:
                q = (x - step - 0.10, 0.20)
                pts = [(q[0] + (a[0] - q[0]) * k / 5, 0.21,
                        0.02 - 0.40 * (k / 5) * (1 - k / 5) * 0.8)
                       for k in range(6)]
                for c, e in zip(pts, pts[1:]):
                    s.line(c, e, EDGE, 1.3)
        s.box(-0.05, -0.02, HIGH + 0.01, W + 0.10, 0.28, 0.17)
        return s
    if kind == "panel":
        s.box(-0.05, 0.0, 2.05, 2.5, 0.22, 0.07)
        for i, x in enumerate((1.60, 0.78, 0.0)):
            y = 0.04 + 0.06 * i
            s.face([(x, y, 0.0), (x + 0.80, y, 0.0), (x + 0.80, y, 2.04),
                    (x, y, 2.04)], 110 + 35 * i, EDGE, 1.3)
            for z in (0.0, 0.50, 1.00, 1.50, 1.97):
                s.face([(x, y, z), (x + 0.80, y, z), (x + 0.80, y, z + 0.06),
                        (x, y, z + 0.06)], 245, EDGE, 0.8)
        return s
    # shutters: a leaf shut, the other half open
    c, r = math.cos(math.radians(50)), math.sin(math.radians(50))

    def leaf(at):
        def face(x0, x1, z0, z1, tone, w=1.1):
            s.face([(*at(x0), z0), (*at(x1), z0), (*at(x1), z1),
                    (*at(x0), z1)], tone, EDGE, w)
        face(0.0, 0.92, 0.04, HIGH - 0.04, 45, 1.4)
        for k in range(8):
            z = 0.22 + k * 0.17
            face(0.12, 0.80, z, z + 0.11, 210, 0.9)
        for a, b in ((0.0, 0.12), (0.80, 0.92)):
            face(a, b, 0.04, HIGH - 0.04, 165)
        face(0.12, 0.80, 0.04, 0.18, 165)
        face(0.12, 0.80, HIGH - 0.17, HIGH - 0.04, 165)
    for a in ((0.0, LOW, 0.05, HIGH), (W, LOW, 0.05, HIGH)):
        s.box(a[0] - 0.02, -0.02, a[1], a[2], 0.06, a[3])
    s.box(-0.02, -0.02, HIGH, W + 0.07, 0.06, 0.05)
    s.box(-0.02, -0.02, -0.05, W + 0.07, 0.06, 0.05)
    leaf(lambda x: (0.04 + x, 0.0))
    leaf(lambda x: (W - 0.02 - x * c, x * r))
    return s


ISO.update({"drape_" + k: _draw(lambda k=k: _blind_iso(k))
            for k in ("dual", "roman", "venetian", "alu", "honeycomb",
                      "vertical", "panel", "shutters")})
ISO.update({"drape_" + k: _draw(lambda k=k: _drape_iso(k))
            for k in ("tool", "wave", "double", "roller", "sheer",
                      "blackout", "boxed", "tied", "cafe")})
ISO.update({"drape_" + k: _draw(lambda k=k: _heading_iso(k))
            for k in ("pinch", "box", "inverted", "pencil", "eyelet",
                      "pocket", "tab")})

#: a feature ceiling's materials against plaster: wood and gold brighter,
#: walnut and black darker — the inlays read as lines of light
_CEIL_GAIN = {"oak": 1.7, "walnut": 0.55, "gold": 2.6, "silver": 2.4,
              "spot": 2.8, "trim": 2.0, "black": 0.3}


def _fceiling_iso(kind: str) -> Scene:
    """A feature ceiling's preset — the very faces of ceilings.py, upside
    down (seen from below: what hangs lowest stands highest)."""
    from . import ceilings as CE
    s = Scene()
    faces, lines = CE.card(kind)
    got = []
    for pts, holes, mat in faces:
        n = _normal(pts)
        if _front(n) <= 1e-9:
            continue
        depth = sum(q[0] + q[1] + q[2] for q in pts) / len(pts)
        got.append((depth, pts, holes,
                    min(int(_tone(n) * _CEIL_GAIN.get(mat, 1.0)), 250)))
    got.sort(key=lambda t: t[0])
    for _d, pts, holes, a in got:
        if holes:
            s.holed(pts, holes, a)
        else:
            s.face(pts, a, 0, 0.0)
    for a, b in lines:
        s.line(a, b, EDGE, 1.0)
    return s


def _ceiling_cards() -> None:
    from . import ceilings as CE
    ISO.update({"ceil_" + k: _draw(lambda k=k: _fceiling_iso(k))
                for k in CE.BY_KEY})
    ISO["ceil_tool"] = _draw(lambda: _fceiling_iso("wood_frame"))


_ceiling_cards()


def _pro_cards() -> None:
    """The column orders and the shaped columns and beams: their tables are
    the library's (Pro); read when there."""
    from . import library as LB
    got = {
        **{f"col_{k}": _draw(lambda s=s, b=b, c=c: _col_order_iso(s, b, c))
           for k, _l, s, b, c, _t in LB.COLUMN_ORDERS},
        **{f"col_{k}": _draw(lambda w=w: _col_section_iso(w))
           for k, _l, w, _t in LB.COLUMN_SECTIONS},
        **{f"beam_{k}": _draw(lambda a=(sec, w, h, tf, tw):
                              _beam_section_iso(*a))
           for k, _l, sec, w, h, tf, tw, _t in LB.BEAM_SECTIONS},
    }
    # (the Lite has none of these cards: nothing drawn for them there)
    ISO.update({k: v for k, v in got.items() if k in LB.PICS})


_pro_cards()
