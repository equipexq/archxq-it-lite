# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLINDS — their geometry (PLANO_INTERIORES.md, C3, 16/12/2026 — Pro): the
venetian (wood, aluminium), the vertical one, the panel track, the roman,
the honeycomb, day and night, the shutters; ``drapery.roller`` is the
first one's. Pure: (s, t, z) as drapery.py — along the opening, into the
room, up.

They move as the real ones: the slats of a venetian pile up on its bottom
bar, a roman's cloth hangs in the folds it lost in height, a vertical's
vanes turn square before they gather. ``opened`` 0–1; ``tilt`` 0 (closed)
– 1 (the slats flat, all the view).
"""
from __future__ import annotations

import math

from . import drapery as D

#: a roman's fold, a cell of a honeycomb, a day-and-night band (m)
ROMAN, CELL = 0.28, 0.038
BAND, VOILE = 0.075, 0.050
#: a vertical's vane gathered, its rail; a panel's track
GATHER, V_RAIL = 0.016, 0.034
P_STEP, P_LAP, P_RAIL = 0.016, 0.05, 0.018
STRAP = 0.036              # m: a wooden strip across a panel
LEAF = 0.028               # m: a shutter leaf's thickness
FRAME = 0.035              # m: its frame's width
CORD = (0.90, 0.90, 0.88)


# ---- pieces -------------------------------------------------------------------------
def bar(s0, s1, prof, part, color, opacity=1.0, soft=False,
        ends=True) -> list:
    """A section ``prof`` [(t, z), …] (counter-clockwise) along s."""
    n = len(prof)
    out = [D._face([(s0, *prof[(k + 1) % n]), (s1, *prof[(k + 1) % n]),
                    (s1, *prof[k]), (s0, *prof[k])], part, color, opacity,
                   soft) for k in range(n)]
    if ends:
        out.append(D._face([(s0, *q) for q in reversed(prof)], part, color,
                           opacity))
        out.append(D._face([(s1, *q) for q in prof], part, color, opacity))
    return out


def sheet(s0, s1, line, color, opacity=1.0, soft=True) -> list:
    """A cloth along s: ``line`` [(t, z), …] from its top down."""
    return [D._face([(s0, *b), (s1, *b), (s1, *a), (s0, *a)], "fabric",
                    color, opacity, soft) for a, b in zip(line, line[1:])]


def _slat(t, z, half, thick, a) -> list:
    """A flat slat's section turned by ``a``."""
    c, s = math.cos(a), math.sin(a)
    return [(t + x * c - y * s, z + x * s + y * c) for x, y in (
        (-half, -thick), (half, -thick), (half, thick), (-half, thick))]


def _lens(t, z, half, thick, a) -> list:
    """A louvre's section: thicker in its middle."""
    c, s = math.cos(a), math.sin(a)
    return [(t + x * c - y * s, z + x * s + y * c) for x, y in (
        (-half, 0.0), (-half * 0.5, -thick), (half * 0.5, -thick),
        (half, 0.0), (half * 0.5, thick), (-half * 0.5, thick))]


def _dark(c, k=0.72) -> tuple:
    return tuple(x * k for x in c)


def _cord(s, t, z0, z1, color=CORD, r=0.0011) -> list:
    return D.box(s - r, s + r, t - r, t + r, z0, z1, "cord", color)


def _loop(s, t, z0, z1, color=CORD) -> list:
    """An endless cord and its weight at the wall."""
    out = _cord(s, t - 0.012, z0, z1, color) + _cord(s, t + 0.012, z0, z1,
                                                     color)
    return out + D.box(s - 0.006, s + 0.006, t - 0.017, t + 0.017,
                       z0 - 0.045, z0, "weight", color)


# ---- up and down --------------------------------------------------------------------
def venetian(s0, s1, z0, z1, t, color, slat=0.05, tilt=0.65, opened=0.0,
             wood=True, ladder="cord") -> list:
    """Horizontal slats on ladders: those not hanging lie on the bottom
    bar, as they do."""
    half = slat / 2
    rail, foot = (0.045, 0.020) if wood else (0.028, 0.012)
    pile = 0.0046 if wood else 0.0024
    pitch = slat * 0.84
    deep = max(half + 0.003, 0.014)
    out = D.box(s0, s1, t - deep, t + deep, z1 - rail, z1, "rail", color)
    top = z1 - rail
    H = top - z0
    n = max(2, int((H - foot) / pitch))
    pitch = (H - foot) / n
    least = foot + n * pile + 0.006
    L = H - min(max(opened, 0.0), 1.0) * max(H - least, 0.0)
    k = n if opened <= 0 else min(n, max(0, int(
        (L - foot - n * pile) / max(pitch - pile, 1e-4))))
    low = top - L
    out += D.box(s0, s1, t - half, t + half, low, low + foot, "bar", color)
    down = n - k
    if down:                                  # the pile: never too many
        each = max(1, math.ceil(down / 14))
        z = low + foot + 0.0006
        while down > 0:
            g = min(each, down)
            out += D.box(s0 + 0.002, s1 - 0.002, t - half, t + half, z,
                         z + pile * g - 0.0012, "slat", color)
            z, down = z + pile * g, down - g
    a = math.radians(74.0) * (1.0 - min(max(tilt, 0.0), 1.0))
    for i in range(k):
        z = top - pitch * (i + 0.5)
        if wood:
            out += bar(s0 + 0.002, s1 - 0.002,
                       _slat(t, z, half, 0.0016, a), "slat", color)
        else:                                 # a thin curved one
            c, s = math.cos(a), math.sin(a)
            line = [(t + x * c - y * s, z + x * s + y * c) for x, y in (
                (half, 0.0), (0.0, slat * 0.10), (-half, 0.0))]
            out += sheet(s0 + 0.002, s1 - 0.002, line, color)
    W = s1 - s0
    side = min(0.15, W * 0.2)
    m = max(2, math.ceil((W - 2 * side) / 0.62) + 1)
    reach = half * math.cos(a) + 0.002 if k else half + 0.002
    for i in range(m):
        s = s0 + side + (W - 2 * side) * i / (m - 1)
        for q in (t - reach, t + reach):
            if ladder == "tape":
                w = 0.017
                out.append(D._face([(s - w, q, low), (s + w, q, low),
                                    (s + w, q, top), (s - w, q, top)],
                                   "fabric", _dark(color)))
            else:
                out += _cord(s, q, low + foot, top, _dark(color))
    s, z = s1 - min(0.06, W * 0.1), top - H * 0.45
    f = t + deep + 0.004
    out += _cord(s, f, z, top, _dark(color))
    out += D.box(s - 0.005, s + 0.005, f - 0.005, f + 0.005, z - 0.035, z,
                 "tassel", color if wood else CORD)
    return out


def _folds(z0, z1) -> tuple:
    n = max(3, round((z1 - z0) / ROMAN))
    return n, (z1 - z0) / n


def _hang(z0, z1, k) -> tuple:
    """A roman with ``k`` folds up: (where its flat part ends, [(a fold's
    top, its cloth)], its foot)."""
    n, fh = _folds(z0, z1)
    full, part, step = int(k), k - int(k), 0.030
    z = z1 - (n - k) * fh
    loops = [(z, part * fh)] if part > 1e-4 else []
    low = step * min(part * 4.0, 1.0) if loops else 0.0
    loops += [(z - low - i * step, fh) for i in range(full)]
    return z, loops, min([z] + [q - c / 2 for q, c in loops])


def rise(kind: str, z0: float, z1: float, slat: float = 0.05) -> float:
    """How far its foot goes up, all the way."""
    H = z1 - z0
    if kind in ("venetian", "alu"):
        wood = kind == "venetian"
        rail, foot = (0.045, 0.020) if wood else (0.028, 0.012)
        n = max(2, int((H - rail - foot) / (slat * 0.84)))
        return max(H - rail - foot - n * (0.0046 if wood else 0.0024)
                   - 0.006, 0.05)
    if kind == "honeycomb":
        h = H - 0.026 - 0.016
        return max(h - max(6, round(h / CELL)) * 0.0030, 0.05)
    if kind == "roman":
        return max(_hang(z0, z1, _folds(z0, z1)[0] - 0.55)[2] - z0, 0.05)
    return max(H - 0.034, 0.05)


def roman(s0, s1, z0, z1, t, color, opacity=1.0, opened=0.3) -> list:
    """A flat cloth on rods: raised, it hangs in deep folds, the upper one
    before the lower."""
    rail = 0.030
    out = D.box(s0, s1, t - 0.014, t + 0.002, z1 - rail, z1, "rail", color)
    n, fh = _folds(z0, z1)
    want = z0 + min(max(opened, 0.0), 1.0) * (
        _hang(z0, z1, n - 0.55)[2] - z0)
    lo, hi = 0.0, n - 0.55
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _hang(z0, z1, mid)[2] < want else (lo, mid)
    end, loops, _low = _hang(z0, z1, lo)
    front = t + 0.004
    line, z = [(front, z1 - 0.001)], z1
    rods = []
    while z - fh > end + 0.02:
        line += [(front + 0.007, z - fh * 0.55), (front, z - fh)]
        z -= fh
        rods.append(z)
    line.append((front, end))
    out += sheet(s0, s1, line, color, opacity)
    for z in rods:                            # the rods seen through
        out += D.box(s0, s1, front, front + 0.003, z - 0.005, z + 0.005,
                     "rod", _dark(color, 0.9))
    m = len(loops)
    for j, (z, c) in enumerate(loops):
        f = front + 0.010 + (m - 1 - j) * 0.007
        low = z - c / 2
        down = [(front, z), (f, z - c * 0.10), (f + 0.005, z - c * 0.30),
                (f, low)]
        out += sheet(s0, s1, down, color, opacity)
        back = loops[j + 1][0] if j + 1 < m else z - 0.004
        out += sheet(s0, s1, [(f, low), (f - 0.005, low + 0.004)], color,
                     opacity, soft=False)
        out += sheet(s0, s1, [(f - 0.005, low + 0.004), (front, back)],
                     color, opacity)
    if not loops:
        out += D.box(s0, s1, front - 0.004, front + 0.004, z0, z0 + 0.018,
                     "bar", _dark(color, 0.9))
    return out


def honeycomb(s0, s1, z0, z1, t, color, opacity=1.0, opened=0.3,
              metal=D.METAL) -> list:
    """Cells of cloth one over the other: they close as it goes up."""
    rail, foot = 0.026, 0.016
    out = D.box(s0, s1, t - 0.017, t + 0.017, z1 - rail, z1, "rail", metal)
    top = z1 - rail
    H = top - z0 - foot
    n = max(6, round(H / CELL))
    least = n * 0.0030
    L = H - min(max(opened, 0.0), 1.0) * (H - least)
    p = L / n
    leg = H / n / 2 * 1.22
    d = math.sqrt(max(leg ** 2 - (p / 2) ** 2, 1e-6))
    for way in (1.0, -1.0):
        line = []
        for k in range(n):
            z = top - k * p
            line += [(t + way * 0.003, z), (t + way * (0.003 + d), z - p / 2)]
        line.append((t + way * 0.003, top - L))
        fs = sheet(s0 + 0.002, s1 - 0.002, line, color, opacity)
        if way > 0:                # a line from a cell to the next
            for i, f in enumerate(fs):
                f["soft"] = 2 + i // 2
        out += fs
    out += D.box(s0, s1, t - 0.013, t + 0.013, top - L - foot, top - L,
                 "bar", metal)
    return out


def dual(s0, s1, z0, z1, t, color, opened=0.3, tilt=0.5, metal=D.METAL,
         r=0.024) -> list:
    """Day and night: one cloth of bands, opaque and sheer, before and
    behind — ``tilt`` slides one past the other."""
    end, axis = 0.014, z1 - 0.034
    low = axis - (axis - z0) * (1.0 - min(max(opened, 0.0), 1.0))
    out = []
    for a, b in ((s0, s0 + 0.008), (s1 - 0.008, s1)):
        out += D.box(a, b, t - 0.030, t + 0.030, z1 - 0.068, z1, "bracket",
                     metal)
    a, b = s0 + end, s1 - end
    out += D.tube(a, b, t, axis, r, "fabric", color)
    foot = low + 0.022
    per = BAND + VOILE
    for q, shift in ((t + r * 0.55, 0.0),
                     (t - r * 0.55, per / 2 * (1.0 - min(max(tilt, 0.0),
                                                         1.0)))):
        z = foot - per + shift
        while z < axis - 1e-4:
            for h0, h1, thick in ((z, z + BAND, True),
                                  (z + BAND, z + per, False)):
                h0, h1 = max(h0, foot), min(h1, axis)
                if h1 - h0 > 1e-4:
                    out += sheet(a, b, [(q, h1), (q, h0)],
                                 color if thick else D.WHITE,
                                 1.0 if thick else 0.42)
            z += per
    out += D.box(a, b, t - r * 0.55 - 0.003, t + r * 0.55 + 0.003, low, foot,
                 "bar", metal)
    out += _loop(s1 - 0.0075, t, z0 + 0.25 * (axis - z0), axis)
    return out


# ---- aside --------------------------------------------------------------------------
def vanes_of(W: float, slat: float) -> tuple:
    """(how many vanes, their step shut): each laps the next a little."""
    n = max(2, math.ceil((W - slat * 0.1) / (slat * 0.90)))
    return n, W / n


def vertical_cover(W: float, opened: float, slat: float) -> float:
    n, _p = vanes_of(W, slat)
    least = min(n * GATHER, W)
    return W - min(max(opened, 0.0), 1.0) * (W - least)


def vertical(s0, s1, z0, z1, t, color, opacity=1.0, slat=0.127, tilt=0.3,
             opened=0.0, metal=D.METAL) -> list:
    """Vanes from a rail, gathered by ``s0`` — drawn back, they turn square
    first; a bead chain from foot to foot. (``s1`` < ``s0``: the other way.)
    The rail is ``vertical_rail``."""
    way = 1.0 if s1 > s0 else -1.0
    W = abs(s1 - s0)
    n, step = vanes_of(W, slat)
    w = vertical_cover(W, opened, slat)
    k = min(n, max(0, int(round((w - n * GATHER) / max(step - GATHER,
                                                      1e-4)))))
    top = z1 - V_RAIL - 0.016
    open_ = math.radians(9.0 + 79.0 * min(max(tilt, 0.0), 1.0))
    out, feet = [], []
    for i in range(n):
        piled = i < n - k
        s = i * GATHER + GATHER / 2 if piled else \
            (n - k) * GATHER + (i - (n - k) + 0.5) * step
        a = math.radians(86.0) if piled else open_
        s = s0 + way * s
        x, y = slat / 2 * math.cos(a), slat / 2 * math.sin(a)
        p, q = (s - x, t + y), (s + x, t - y)
        hem = z0 + min(0.045, (top - z0) * 0.1)
        out.append(D._face([(*p, hem), (*q, hem), (*q, top), (*p, top)],
                           "fabric", color, opacity))
        out.append(D._face([(*p, z0), (*q, z0), (*q, hem), (*p, hem)],
                           "fabric", color, 1.0))
        out += D.box(s - 0.006, s + 0.006, t - 0.004, t + 0.004, top - 0.004,
                     z1 - V_RAIL, "hook", metal)
        feet.append((p, piled))
    for (p, a), (q, b) in zip(feet, feet[1:]):     # the bead chain
        if a and b:
            continue
        m, sag, pts = 6, min(0.030, abs(q[0] - p[0]) * 0.30), []
        for j in range(m + 1):
            f = j / m
            pts.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                        + 0.002, z0 + 0.012 - sag * 4 * f * (1 - f)
                        + sag * 0.6))
        for c, d in zip(pts, pts[1:]):
            out.append(D._face([(c[0], c[1], c[2] - 0.0032), (
                d[0], d[1], d[2] - 0.0032), d, c], "ring", D.WHITE, 1.0,
                True))
    return out


def vertical_rail(s0, s1, z0, z1, t, metal=D.METAL, left=True) -> list:
    out = D.box(s0, s1, t - 0.020, t + 0.020, z1 - V_RAIL, z1, "track",
                metal)
    s = s0 + 0.010 if left else s1 - 0.010
    return out + _loop(s, t + 0.026, z0 + 0.15 * (z1 - z0), z1 - V_RAIL / 2)


def panels_of(W: float, wide: float = 0.70) -> tuple:
    """(how many panels, their width): each laps the next 5 cm."""
    m = max(2, math.ceil((W - P_LAP) / (wide - P_LAP) - 1e-6))
    return m, (W + (m - 1) * P_LAP) / m


def panel_cover(W: float, opened: float, wide: float = 0.70) -> float:
    m, pw = panels_of(W, wide)
    least = min(pw + (m - 1) * 0.012, W)
    return W - min(max(opened, 0.0), 1.0) * (W - least)


def panel(s0, s1, z0, z1, t, color, opacity=1.0, opened=0.3, wide=0.70,
          metal=D.METAL, strips=None) -> list:
    """Flat panels, each on its own track, sliding one before the other to
    ``s0``; ``strips``: the colour of wooden ones across them."""
    way = 1.0 if s1 > s0 else -1.0
    W = abs(s1 - s0)
    m, pw = panels_of(W, wide)
    step = (panel_cover(W, opened, wide) - pw) / max(m - 1, 1)
    bar_ = strips or metal
    out = []
    for i in range(m):
        q = t + (i - (m - 1) / 2) * P_STEP
        a, b = s0 + way * i * step, s0 + way * (i * step + pw)
        a, b = min(a, b), max(a, b)
        top = z1 - P_RAIL - 0.002
        out.append(D._face([(a, q, z0), (b, q, z0), (b, q, top),
                            (a, q, top)], "fabric", color, opacity))
        if strips:
            n = max(3, round((top - z0) / 0.55) + 1)
            zs = [z0 + (top - z0 - STRAP) * j / (n - 1) for j in range(n)]
            hs = STRAP
        else:
            zs, hs = [z0, top - 0.022], 0.022
        for z in zs:
            out += D.box(a, b, q - 0.0045, q + 0.0045, z, z + hs, "strip",
                         bar_)
    return out


def panel_rail(s0, s1, z1, t, m: int, metal=D.METAL) -> list:
    d = m * P_STEP / 2 + 0.005
    return D.box(s0, s1, t - d, t + d, z1 - P_RAIL, z1, "track", metal)


# ---- shutters -----------------------------------------------------------------------
def leaves_for(W: float) -> int:
    """Shutter leaves up to 60 cm; more than one: as many each side."""
    n = max(1, math.ceil(W / 0.60 - 1e-6))
    return n if n == 1 or n % 2 == 0 else n + 1


def shutters(s0, s1, z0, z1, t, color, slat=0.089, tilt=0.65, opened=0.0,
             n=None) -> list:
    """Framed leaves with louvres, folding to the two sides; ``t``: the
    room side of their frame."""
    out = []
    back = t - LEAF - 0.008
    out += D.box(s0, s0 + FRAME, back, t, z0, z1, "frame", color)
    out += D.box(s1 - FRAME, s1, back, t, z0, z1, "frame", color)
    for a, b in ((z0, z0 + FRAME), (z1 - FRAME, z1)):
        out += D.box(s0 + FRAME, s1 - FRAME, back, t, a, b, "frame", color)
    a, b = s0 + FRAME + 0.002, s1 - FRAME - 0.002
    n = n or leaves_for(s1 - s0)
    w = (b - a) / n
    one = _leaf(w - 0.002, z0 + FRAME + 0.003, z1 - FRAME - 0.003, color,
                slat, tilt)
    turn = math.radians(90.0) * min(max(opened, 0.0), 1.0)
    left = n // 2 if n > 1 else 1
    for hinge, way, count in ((a, 1.0, left), (b, -1.0, n - left)):
        x, y, face = hinge, t - 0.002, 1.0
        for _k in range(count):
            c, s = math.cos(turn), math.sin(turn)
            # out along (c, ±s); its thickness behind the side it turns on
            for f in one:
                lp = []
                for px, py, pz in f["loop"]:
                    d = py if face > 0 else py + LEAF
                    lp.append((x + way * (px * c - face * d * s),
                               y + face * px * s + d * c, pz))
                out.append(dict(f, loop=lp if way > 0 else lp[::-1]))
            # the next one's hinge: on its other face, at its free edge
            e = -LEAF if face > 0 else LEAF
            x += way * (w * c - face * e * s)
            y += face * w * s + e * c
            face = -face
    return out


def _leaf(w, z0, z1, color, slat, tilt) -> list:
    """One leaf: 0..w along, 0 (its room side)..-LEAF, its louvres."""
    st, up, dn = 0.045, 0.065, 0.085
    H = z1 - z0
    out = D.box(0.0, st, -LEAF, 0.0, z0, z1, "stile", color)
    out += D.box(w - st, w, -LEAF, 0.0, z0, z1, "stile", color)
    cuts = [(z0, z0 + dn), (z1 - up, z1)]
    if H > 1.60:
        m = z0 + H * 0.45
        cuts.insert(1, (m, m + up))
    for a, b in cuts:
        out += D.box(st, w - st, -LEAF, 0.0, a, b, "rail", color)
    ang = math.radians(72.0) * (1.0 - min(max(tilt, 0.0), 1.0))
    for (_a, lo), (hi, _b) in zip(cuts, cuts[1:]):
        h = hi - lo
        k = max(1, round(h / (slat * 0.86)))
        for i in range(k):
            out += bar(st, w - st, _lens(-LEAF / 2, lo + h * (i + 0.5) / k,
                                         slat / 2, 0.0055, ang), "louvre",
                       color, soft=True, ends=False)
    return out
