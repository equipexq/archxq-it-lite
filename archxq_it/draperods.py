# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CURTAINS — their HEADINGS and what holds them (PLANO_INTERIORES.md, C2,
16/12/2026). Pure, as ``drapery`` (the cloth itself): the window's frame
(s, t, z), the same faces.

A heading is the cloth's top: pleats sewn (pinch, box, inverted), gathers
(pencil, rod pocket), rings through it (eyelet), loops (tab). It is a few
outlines of the cloth seen from above, one under the other, the last one
the folds it falls in; between two, the cloth is lofted (triangles: never
a twisted face)."""
from __future__ import annotations

import math

from . import drapery as D

#: sides of a fold under a pleat (its crest is at side 3, its hollow at 9)
SEGS = 12
#: cloth in one fold, m, per heading
FOLD = {"wave": D.FOLD, "pinch": 0.30, "box": 0.32, "inverted": 0.36,
        "pencil": 0.28, "eyelet": 0.40, "pocket": 0.30, "tab": 0.40}
#: headings a rod only can hold
ON_ROD = ("eyelet", "pocket", "tab")
ROD_R = 0.013              # m: a rod's radius
ROD_TOP = 0.045            # m: its axis under the top asked
#: the cloth's top over (+) / under the rod's axis
TOP_AT = {"eyelet": 0.040, "pocket": 0.034, "tab": -0.075}
RING = 0.042               # m: …hung from rings
INSET = 0.045              # m: the cloth starts this far inside a rod's end


# ---- the cloth lofted --------------------------------------------------------------
def _loft(a: list, za: float, b: list, zb: float, color, opacity,
          part="fabric") -> list:
    """The cloth between the outline ``a`` at za (over) and ``b`` at zb:
    flat sides where the two run alike, else two triangles."""
    out = []
    for i in range(len(a) - 1):
        a0, a1, b0, b1 = a[i], a[i + 1], b[i], b[i + 1]
        u, v = (a1[0] - a0[0], a1[1] - a0[1]), (b1[0] - b0[0], b1[1] - b0[1])
        if abs(u[0] * v[1] - u[1] * v[0]) < 1e-9 and abs(
                (b0[0] - a0[0]) * u[1] - (b0[1] - a0[1]) * u[0]) < 1e-9:
            loops = [[(*b1, zb), (*b0, zb), (*a0, za), (*a1, za)]]
        else:
            loops = [[(*b1, zb), (*b0, zb), (*a0, za)],
                     [(*b1, zb), (*a0, za), (*a1, za)]]
        for lp in loops:
            if _area(lp) > 2e-7:
                out.append(D._face(lp, part, color, opacity, True))
    return out


def _area(p) -> float:
    x = y = z = 0.0
    for i in range(1, len(p) - 1):
        a = [p[i][k] - p[0][k] for k in range(3)]
        b = [p[i + 1][k] - p[0][k] for k in range(3)]
        x += a[1] * b[2] - a[2] * b[1]
        y += a[2] * b[0] - a[0] * b[2]
        z += a[0] * b[1] - a[1] * b[0]
    return math.sqrt(x * x + y * y + z * z) / 2


def _pleats(body: list, cell) -> list:
    """An outline made pleat by pleat: ``cell(P)`` → its SEGS points (the
    first one excluded: it is the pleat's before) from 0 to P."""
    n = (len(body) - 1) // SEGS
    out = [(body[0][0], 0.0)]
    for k in range(n):
        s0, s1 = body[k * SEGS][0], body[(k + 1) * SEGS][0]
        out += [(s0 + s, t) for s, t in cell(s1 - s0)]
    return out


def _fingers(spread: float, deep: float):
    def cell(P):
        a = min(spread, P * 0.42)
        c = max(P * 0.30, a)
        fl = [(c - a, deep * 0.9), (c - a / 2, deep * 0.25), (c, deep),
              (c + a / 2, deep * 0.25), (c + a, deep * 0.9),
              (min(c + a * 1.05, P * 0.8), 0.0)]
        rest = SEGS - len(fl)
        s = fl[-1][0]
        return fl + [(s + (P - s) * (i + 1) / rest, 0.0)
                     for i in range(rest)]
    return cell


def _box(share: float, deep: float):
    """A flat fold ``share`` of the pleat wide, standing ``deep`` before
    (or, < 0, behind) the rest."""
    def cell(P):
        b = P * share
        x0 = (P - b) / 2
        # (its sides tuck in a little: cloth folded, not a box)
        tuck = min(0.006, b * 0.1)
        pts = [(x0 / 2, 0.0), (x0 + tuck, 0.0), (x0, deep),
               (x0 + b * 0.25, deep), (x0 + b * 0.5, deep),
               (x0 + b * 0.75, deep), (x0 + b, deep),
               (x0 + b - tuck, 0.0)]
        rest = SEGS - len(pts)
        s = x0 + b
        return pts + [(s + (P - s) * (i + 1) / rest, 0.0)
                      for i in range(rest)]
    return cell


def _gathers(deep: float, waves: int, off: float = 0.0):
    def cell(P):
        return [(P * (i + 1) / SEGS, off + deep * math.sin(
            math.tau * waves * (i + 1) / SEGS + 0.6)) for i in range(SEGS)]
    return cell


def heading(head: str, body: list, z: float, fall: float) -> list:
    """[(z, outline)] from the top down, the folds (``body``) last."""
    if head == "pinch":
        return [(z, _pleats(body, _fingers(0.034, 0.042))),
                (z - 0.085, _pleats(body, _fingers(0.011, 0.030))),
                (z - 0.085 - fall, body)]
    if head == "box":
        p = _pleats(body, _box(0.56, 0.022))
        return [(z, p), (z - 0.10, p), (z - 0.10 - fall, body)]
    if head == "inverted":
        p = _pleats(body, _box(0.24, -0.030))
        return [(z, p), (z - 0.10, p), (z - 0.10 - fall, body)]
    if head == "pencil":
        p = _pleats(body, _gathers(0.008, 3))
        return [(z, p), (z - 0.075, p), (z - 0.075 - fall * 0.8, body)]
    if head == "pocket":
        # (the cloth passes before the rod, a ruffle over it)
        a = _pleats(body, _gathers(0.010, 3, 0.012))
        b = _pleats(body, _gathers(0.005, 3, ROD_R + 0.009))
        return [(z, a), (z - 0.020, b), (z - 0.052 - fall * 0.8, body)]
    if head == "tab":
        p = [(s, t * 0.35) for s, t in body]
        return [(z, p), (z - fall, body)]
    return [(z, body)]                    # eyelet, wave: the folds, whole


def _turned(pts: list, s0: float, way: float, t: float) -> list:
    P = [(s0 + way * s, t + dt) for s, dt in pts]
    return P[::-1] if way < 0 else P


def leaf(s0: float, s1: float, t: float, z0: float, z1: float, cloth: float,
         color, opacity=1.0, head="pinch", seed=1) -> tuple:
    """One cloth between s0 (its outer edge) and s1, its top made as
    ``head``. → (faces, [s of each pleat / ring], the folds' outline)."""
    way = 1.0 if s1 > s0 else -1.0
    n = D.folds_of(cloth, FOLD.get(head, D.FOLD))
    body = D.path(abs(s1 - s0), cloth, n, SEGS, seed)
    fall = min(0.38, (z1 - z0) * 0.30)
    rows = heading(head, body, z1, fall)
    out = []
    lines = [(z, _turned(p, s0, way, t)) for z, p in rows]
    for (za, a), (zb, b) in zip(lines, lines[1:]):
        out += _loft(a, za, b, zb, color, opacity)
    low, plan = lines[-1]
    if opacity < 1.0 and low - z0 > 4 * D.HEM:
        out += _loft(plan, low, plan, z0 + D.HEM, color, opacity)
        out += _loft(plan, z0 + D.HEM, plan, z0, color,
                     1.0 - (1.0 - opacity) ** 2)
    else:
        out += _loft(plan, low, plan, z0, color, opacity)
    marks = []
    for k in range(n):
        p0 = body[k * SEGS][0]
        P = body[(k + 1) * SEGS][0] - p0
        if head == "eyelet":            # where the cloth crosses the rod
            for i in (0, SEGS // 2):
                j = k * SEGS + i
                a, b = body[max(j - 1, 0)], body[min(j + 1, len(body) - 1)]
                marks.append((s0 + way * body[j][0],
                              math.atan2(b[1] - a[1], way * (b[0] - a[0]))))
        elif head == "tab":
            marks.append((s0 + way * (p0 + P * 0.25), 0.0))
            marks.append((s0 + way * (p0 + P * 0.75), 0.0))
        else:
            marks.append((s0 + way * (p0 + P * (0.5 if head in (
                "box", "inverted") else 0.30)), 0.0))
    return out, marks


def tied_leaf(s0, s1, t, z0, z1, cloth, color, opacity=1.0, head="pencil",
              tie=0.95, seed=1) -> tuple:
    """A leaf closed at its top, drawn to its side by a tie at ``tie`` over
    its foot, falling from there. → (faces, marks, the tie: (s, t, z,
    half width, half depth))."""
    way = 1.0 if s1 > s0 else -1.0
    W = abs(s1 - s0)
    n = max(3, min(D.folds_of(cloth, 0.40), max(6, round(cloth / 0.55))))
    H = z1 - z0
    zt = z0 + min(max(tie, H * 0.2), H * 0.75)
    held = max(min(D.stacked(cloth) * 0.55, W * 0.45), 0.06)
    foot = min(held * 1.9, W * 0.8)

    def at(w, squeeze):
        # (a wide one gathers much cloth: never as deep as the wall is near)
        p = D.path(w, cloth, n, SEGS, seed)
        k = min(squeeze, 0.085 / max(max(abs(dt) for _s, dt in p), 1e-6))
        return [(s, dt * k) for s, dt in p]
    top = at(W, 1.0)
    fall = min(0.22, (z1 - zt) * 0.25)
    rows = heading(head if head not in ("wave", "eyelet") else "wave", top,
                   z1, fall)
    z = rows[-1][0]

    steps = 5
    for k in range(1, steps + 1):
        u = (1.0 - k / steps) ** 2       # (closer where it turns, at the tie)
        w = held + (W - held) * u ** 0.55
        rows.append((zt + (z - zt) * u, at(w, 0.62 + 0.38 * u)))
    rows.append((zt - 0.035, at(held, 0.62)))
    for f, g in ((0.12, 0.45), (0.32, 0.80), (0.62, 0.96)):
        rows.append((zt - 0.035 - (zt - 0.035 - z0) * f,
                     at(held + (foot - held) * g, 0.62 + 0.38 * g)))
    rows.append((z0, at(foot, 1.0)))
    lines = [(zz, _turned(p, s0, way, t)) for zz, p in rows]
    out = []
    for (za, a), (zb, b) in zip(lines, lines[1:]):
        out += _loft(a, za, b, zb, color, opacity)
    mid = at(held, 0.62)
    marks = [(s0 + way * (top[k * SEGS][0] + top[(k + 1) * SEGS][0]) / 2,
              0.0) for k in range(n)]
    return out, marks, (s0 + way * held / 2, t, zt - 0.018, held / 2 + 0.008,
                        D.depth(mid) / 2 + 0.008)


def tie_band(at, t_wall, color, metal, outer: float) -> list:
    """The tie round the held cloth, and its hook on the wall."""
    s, t, z, a, b = at
    n, h = 16, 0.028
    ring = [(s + a * math.cos(math.tau * k / n),
             t + b * math.sin(math.tau * k / n)) for k in range(n)]
    out = []
    for k in range(n):
        p, q = ring[k], ring[(k + 1) % n]
        out.append(D._face([(*p, z - h), (*q, z - h), (*q, z + h),
                            (*p, z + h)], "fabric", color, 1.0, True))
    out += D.box(outer - 0.006, outer + 0.006, t_wall + 0.001, t, z - 0.005,
                 z + 0.005, "bracket", metal)
    return out


# ---- what holds it -----------------------------------------------------------------
def _lathe(prof: list, s: float, way: float, t: float, z: float, color,
           n: int = 12) -> list:
    """A turned piece along the rod: ``prof`` = [(how far, its radius)]."""
    out = []
    ring = [(math.cos(math.tau * k / n), math.sin(math.tau * k / n))
            for k in range(n)]

    def p(q, c):
        return (s + way * q[0], t + q[1] * c[0], z + q[1] * c[1])
    for a, b in zip(prof, prof[1:]):
        for k in range(n):
            c, d = ring[k], ring[(k + 1) % n]
            lp = [p(a, c), p(b, c), p(b, d), p(a, d)]
            if a[1] < 1e-6:
                lp = [p(a, c), p(b, c), p(b, d)]
            elif b[1] < 1e-6:
                lp = [p(a, c), p(b, c), p(a, d)]
            if way > 0:
                lp.reverse()
            out.append(D._face(lp, "rod", color, 1.0, True))
    return out


#: a rod's ends: [(m along it, its radius)]
FINIALS = {
    "ball": [(0, ROD_R), (0.004, 0.017), (0.010, 0.012), (0.014, 0.019),
             (0.024, 0.028), (0.036, 0.030), (0.048, 0.026), (0.057, 0.015),
             (0.061, 0.0)],
    "cap": [(0, ROD_R), (0.0005, 0.019), (0.034, 0.019), (0.035, 0.0)],
    "point": [(0, ROD_R), (0.004, 0.020), (0.010, 0.013), (0.016, 0.022),
              (0.030, 0.025), (0.050, 0.017), (0.078, 0.005), (0.084, 0.0)]}


def finial_len(kind: str) -> float:
    return FINIALS.get(kind, FINIALS["ball"])[-1][0]


def rod(s0, s1, t, z, color, finial="ball", room=(1.0, 1.0)) -> list:
    """A round rod with its two ends; ``room``: what is free past each end
    (too little for the finial: a flat end)."""
    out = D.tube(s0, s1, t, z, ROD_R, "rod", color, 12)
    if finial == "none":
        return out
    prof = FINIALS.get(finial, FINIALS["ball"])
    for s, way, free in ((s0, -1.0, room[0]), (s1, 1.0, room[1])):
        p = prof if free >= prof[-1][0] + 0.004 else (
            FINIALS["cap"] if free >= 0.040 else None)
        if p:
            out += _lathe(p, s, way, t, z, color)
    return out


def rod_arms(s0, s1, t0, t, z, color, ceil=None) -> list:
    """The rod's brackets: by its ends — and its middle over 2 m. On the
    wall (``t0``), or hung from the ceiling (``ceil``, its height)."""
    at = [s0 + 0.022, s1 - 0.022]
    if s1 - s0 > 2.0:
        at.insert(1, (s0 + s1) / 2)
    out = []
    for s in at:
        if ceil is not None:
            out += D.box(s - 0.005, s + 0.005, t - 0.005, t + 0.005,
                         z + ROD_R, ceil - 0.004, "bracket", color)
            out += D.box(s - 0.020, s + 0.020, t - 0.020, t + 0.020,
                         ceil - 0.004, ceil, "bracket", color)
        else:
            out += D.box(s - 0.006, s + 0.006, t0 + 0.005, t + 0.004,
                         z - ROD_R - 0.013, z - ROD_R - 0.001, "bracket",
                         color)
            out += D.box(s - 0.017, s + 0.017, t0 + 0.001, t0 + 0.005,
                         z - 0.055, z + 0.025, "bracket", color)
    return out


def _annulus(c, e1, e2, r0, r1, color, n=10, part="ring") -> list:
    """A flat ring round ``c``, in the plane of e1, e2."""
    def p(r, k):
        a = math.tau * k / n
        x, y = r * math.cos(a), r * math.sin(a)
        return tuple(c[i] + x * e1[i] + y * e2[i] for i in range(3))
    return [D._face([p(r0, k), p(r1, k), p(r1, k + 1), p(r0, k + 1)], part,
                    color, 1.0, True) for k in range(n)]


def rings(marks, t, z, color, drop: float) -> list:
    """A ring round the rod over each pleat, its eye down to the cloth."""
    out = []
    r0, r1 = ROD_R + 0.005, ROD_R + 0.010
    c = z - 0.004
    for s, _a in marks:
        for ds in (-0.002, 0.002):
            out += _annulus((s + ds, t, c), (0, 1, 0), (0, 0, 1), r0, r1,
                            color)
        if c - r1 > drop:
            out += D.box(s - 0.0015, s + 0.0015, t - 0.0015, t + 0.0015,
                         drop - 0.01, c - r1 + 0.001, "ring", color)
    return out


def eyelets(marks, t, z, color) -> list:
    """The metal rings the rod passes through, flat on the cloth."""
    out = []
    for s, a in marks:
        e1 = (math.cos(a), math.sin(a), 0.0)
        nn = (-math.sin(a), math.cos(a), 0.0)
        for d in (-0.0015, 0.0015):
            c = (s + nn[0] * d, t + nn[1] * d, z)
            out += _annulus(c, e1, (0, 0, 1), ROD_R + 0.004, ROD_R + 0.016,
                            color, 12)
    return out


def tabs(marks, t, z, low, color, opacity, half=0.022) -> list:
    """The loops over the rod: up its front, over, down its back."""
    r = ROD_R + 0.003
    ring = [(r, low)] + [(r * math.cos(a), z + r * math.sin(a))
                         for a in (math.pi * k / 6 for k in range(7))] \
        + [(-r, low)]
    out = []
    for s, _a in marks:
        for (a, za), (b, zb) in zip(ring, ring[1:]):
            out.append(D._face([(s - half, t + a, za), (s + half, t + a, za),
                                (s + half, t + b, zb), (s - half, t + b, zb)],
                               "fabric", color, opacity, True))
    return out


def pelmet(s0, s1, t0, t1, z0, z1, color, lid=True, board=0.018) -> list:
    """The box before the track: front, two sides, its top when it does not
    meet the ceiling."""
    out = D.box(s0, s1, t1 - board, t1, z0, z1, "box", color)
    for a in (s0, s1 - board):
        out += D.box(a, a + board, t0 + 0.001, t1 - board, z0, z1, "box",
                     color)
    if lid:
        out += D.box(s0 + board, s1 - board, t0 + 0.001, t1 - board,
                     z1 - board, z1, "box", color)
    return out


def valance(s0, s1, t0, t1, z0, z1, color, opacity=1.0, seed=3,
            full=1.9) -> list:
    """A short gathered cloth before the track, turned back to the wall at
    its two ends, under a thin board."""
    n = max(4, round((s1 - s0) * full / 0.22))
    body = D.path(s1 - s0, (s1 - s0) * full, n, SEGS, seed)
    mid = t1 - 0.035
    body = [(s, dt * 0.75) for s, dt in body]
    rows = heading("pencil", body, z1 - 0.012, min(0.12, (z1 - z0) * 0.4))
    out = []
    lines = [(z, _turned(p, s0, 1.0, mid)) for z, p in rows]
    for (za, a), (zb, b) in zip(lines, lines[1:]):
        out += _loft(a, za, b, zb, color, opacity)
    out += _loft(lines[-1][1], lines[-1][0], lines[-1][1], z0, color, opacity)
    for s in (s0, s1):
        out.append(D._face([(s, t0 + 0.002, z0), (s, mid, z0),
                            (s, mid, z1 - 0.012), (s, t0 + 0.002,
                                                   z1 - 0.012)],
                           "fabric", color, opacity, True))
    out += D.box(s0, s1, t0 + 0.001, mid, z1 - 0.012, z1, "box", color)
    return out
