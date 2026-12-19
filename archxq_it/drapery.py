# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CURTAINS AND BLINDS — their geometry (PLANO_INTERIORES.md, C0,
16/12/2026). Pure: no Qt, no host. (``curtain.py`` is the curtain WALL.)

Everything is made in the window's own frame — (s, t, z): ``s`` along the
track, ``t`` off the wall into the room, ``z`` up — and put in place by
``placed``. A face: ``{"loop", "part", "color", "opacity", "soft"}``;
``soft``: the folds' edges between two such faces are not drawn (a cloth
seen through — ``opacity`` < 1 — draws none at all, not even a fold's
outline: black lines over it read as bars). A cloth is one sheet, painted
on BOTH sides (the host's ``attrs["back"] = True``).

THE CLOTH KEEPS ITS LENGTH. A fold is the curve a strip of cloth takes
when its ends are pushed together (the elastica, as the sine-generated
curve): its direction swings θ = θm·cos φ along it, so a fold of cloth L
covers L·J0(θm). Closed, half open or stacked aside it is the same cloth —
the folds get narrower and deeper by themselves, never a second drawing.
"""
from __future__ import annotations

import math
import random

#: cloth / width covered when closed (a wave heading: 2×)
FULLNESS = 2.0
#: cloth in ONE whole fold, m (a wave track's gliders are 8 cm apart)
FOLD = 0.32
#: a fold this tight is stacked: no tighter (its sides would touch)
TIGHT = 0.20
SEGS = 10                 # sides of a fold
SHEER = 0.60              # a voile's opacity: its folds read, the window too
HEM = 0.10                # a voile's hem, m: the cloth twice, less clear
TRACK = 0.022             # a track's height, m
EVEN = 0.07               # folds differ by up to this share (cloth, not tin)

WHITE = (0.93, 0.93, 0.92)
LINEN = (0.80, 0.74, 0.65)
METAL = (0.62, 0.63, 0.65)


def _j0(th: float, n: int = 48) -> float:
    """How much of its length a fold swinging ±th covers."""
    return sum(math.cos(th * math.cos(math.tau * (k + 0.5) / n))
               for k in range(n)) / n


def swing(ratio: float) -> float:
    """The θm whose fold covers ``ratio`` of its cloth."""
    ratio = min(max(ratio, TIGHT), 1.0)
    lo, hi = 0.0, 2.3                     # (J0 falls all the way there)
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _j0(mid) > ratio else (lo, mid)
    return (lo + hi) / 2


def folds_of(cloth: float, fold: float = FOLD) -> int:
    return max(2, round(cloth / fold))


def stacked(cloth: float) -> float:
    """The width it takes pushed aside."""
    return cloth * TIGHT


def path(width: float, cloth: float, n: int, segs: int = SEGS,
         seed: int = 1) -> list:
    """The cloth seen from above: (s, t) points, from s = 0 to ``width``,
    t about 0. Its folds slightly uneven, always the same for a ``seed``."""
    ratio = min(max(width / cloth, TIGHT), 0.999)
    th = swing(ratio)
    rnd = random.Random(seed)
    share = [1.0 + rnd.uniform(-EVEN, EVEN) for _ in range(n)]
    total = sum(share)
    fine = 8                                # steps inside a side
    pts, s, t = [(0.0, 0.0)], 0.0, 0.0
    for sh in share:
        d = cloth * sh / total / (segs * fine)
        for k in range(segs * fine):
            a = th * math.cos(math.tau * (k + 0.5) / (segs * fine))
            s += d * math.cos(a)
            t += d * math.sin(a)
            if (k + 1) % fine == 0:
                pts.append((s, t))
    fit = width / s if s > 1e-9 else 1.0     # (the last tenths of a mm)
    return [(x * fit, y) for x, y in pts]


def depth(pts: list) -> float:
    ts = [t for _s, t in pts]
    return max(ts) - min(ts)


def _face(loop, part, color, opacity=1.0, soft=False) -> dict:
    return {"loop": loop, "part": part, "color": color, "opacity": opacity,
            "soft": soft}


def box(s0, s1, t0, t1, z0, z1, part, color) -> list:
    def p(a, b, c):
        return (s1 if a else s0, t1 if b else t0, z1 if c else z0)
    q = [((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)),
         ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
         ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
         ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
         ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)),
         ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))]
    return [_face([p(*c) for c in f], part, color) for f in q]


def tube(s0, s1, t, z, r, part, color, n: int = 16) -> list:
    """A round bar along the track."""
    ring = [(t + r * math.cos(math.tau * k / n),
             z + r * math.sin(math.tau * k / n)) for k in range(n)]
    out = [_face([(s0, *ring[(k + 1) % n]), (s1, *ring[(k + 1) % n]),
                  (s1, *ring[k]), (s0, *ring[k])],
                 part, color, soft=True) for k in range(n)]
    out.append(_face([(s0, *q) for q in reversed(ring)], part, color))
    out.append(_face([(s1, *q) for q in ring], part, color))
    return out


def leaf(s0, s1, t, z0, z1, cloth, color, opacity=1.0, fold=FOLD,
         seed=1, part="fabric") -> list:
    """One cloth hanging from z1 to z0, its folds about ``t``, gathered
    between s0 and s1."""
    pts = path(abs(s1 - s0), cloth, folds_of(cloth, fold), seed=seed)
    way = 1.0 if s1 > s0 else -1.0
    P = [(s0 + way * s, t + dt) for s, dt in pts]
    if way < 0:
        P.reverse()                     # (both leaves face the room)
    sides = list(zip(P, P[1:]))

    def band(lo, hi, op) -> list:
        return [_face([(*b, lo), (*a, lo), (*a, hi), (*b, hi)], part, color,
                      op, True) for a, b in sides]
    if opacity >= 1.0 or z1 - z0 < 4 * HEM:
        return band(z0, z1, opacity)
    # (seen through: the hem, two cloths, shows)
    return band(z0, z0 + HEM, 1.0 - (1.0 - opacity) ** 2) \
        + band(z0 + HEM, z1, opacity)


def drawn(width: float, opened: float, cloth: float) -> float:
    """What a leaf covers, ``opened`` 0 (closed) … 1 (stacked aside)."""
    least = min(stacked(cloth), width)
    return least + (width - least) * (1.0 - min(max(opened, 0.0), 1.0))


def wave(s0, s1, z0, z1, t, color=LINEN, opacity=1.0, opened=0.3,
         leaves=2, fullness=FULLNESS, fold=FOLD, seed=1,
         flip=False) -> list:
    """A pair (or one leaf) on a track: drawn open to its sides.
    ``flip``: the one leaf gathered at s1, not at s0."""
    W = (s1 - s0) / leaves
    cloth = W * fullness
    w = drawn(W, opened, cloth)
    if leaves == 1 and flip:
        return leaf(s1, s1 - w, t, z0, z1, cloth, color, opacity, fold,
                    seed)
    out = leaf(s0, s0 + w, t, z0, z1, cloth, color, opacity, fold, seed)
    if leaves == 2:
        out += leaf(s1, s1 - w, t, z0, z1, cloth, color, opacity, fold,
                    seed + 1)
    return out


def track(s0, s1, t, z, color=WHITE) -> list:
    """A flat ceiling track, its top at ``z``."""
    return box(s0, s1, t - 0.014, t + 0.014, z - TRACK, z, "track", color)


def arms(s0, s1, t0, t1, z, color=WHITE) -> list:
    """The arms that hold a track off the wall: near its ends, and one
    every 1.20 m at most."""
    a, b = s0 + 0.08, s1 - 0.08
    n = max(1, math.ceil((b - a) / 1.20))
    out = []
    for k in range(n + 1):
        s = a + (b - a) * k / n
        out += box(s - 0.012, s + 0.012, t0 + 0.001, t1 - 0.015,
                   z - 0.014, z - 0.006, "bracket", color)
        out += box(s - 0.016, s + 0.016, t0 + 0.0005, t0 + 0.004,
                   z - 0.050, z - 0.001, "bracket", color)
    return out


def roller(s0, s1, z0, z1, t, color=WHITE, opened=0.35, r=0.022,
           chain=True, opacity=1.0, metal=METAL) -> list:
    """A roller blind hung under z1: the tube and its two brackets, the
    cloth down its back to the bottom bar, the chain at the right."""
    end = 0.014
    axis = z1 - 0.034
    drop = axis - (axis - z0) * (1.0 - min(max(opened, 0.0), 1.0))
    out = box(s0, s0 + 0.008, t - 0.028, t + 0.028, z1 - 0.066, z1,
              "bracket", metal)
    out += box(s1 - 0.008, s1, t - 0.028, t + 0.028, z1 - 0.066, z1,
               "bracket", metal)
    out += tube(s0 + end, s1 - end, t, axis, r, "fabric", color)
    back = t - r - 0.0005
    out.append(_face([(s0 + end, back, drop + 0.024),
                      (s1 - end, back, drop + 0.024),
                      (s1 - end, back, axis), (s0 + end, back, axis)],
                     "fabric", color, opacity))
    out += box(s0 + end, s1 - end, back - 0.006, back + 0.006, drop,
               drop + 0.024, "bar", metal)
    if chain:
        low = z0 + 0.25 * (axis - z0)
        for dt in (-0.018, 0.018):
            out += box(s1 - 0.006, s1 - 0.003, t + dt - 0.0015,
                       t + dt + 0.0015, low, axis, "chain", metal)
        out += box(s1 - 0.006, s1 - 0.003, t - 0.018, t + 0.018,
                   low - 0.003, low, "chain", metal)
    return out


def placed(faces: list, origin, u, n) -> list:
    """(s, t, z) → the model: ``origin`` (x, y, z), ``u`` along the track,
    ``n`` into the room (both unit, in plan)."""
    ox, oy, oz = origin
    return [dict(f, loop=[(ox + s * u[0] + t * n[0],
                           oy + s * u[1] + t * n[1], oz + z)
                          for s, t, z in f["loop"]]) for f in faces]
