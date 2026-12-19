# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""INTERIOR — the way a track goes (PLANO_INTERIORES.md, C4, 16/12/2026;
Pro). A curtain is drawn straight, in (s, t, z) — along its track, into the
room, up (``drapery``, ``draperods``, ``blinds``); here that straight thing
is laid on the walls: a wall's face (``Leg``, straight or curved), or two
of them met at a corner (``Path``), the track turning it with a round bend.
Pure: no document, no Qt."""
from __future__ import annotations

import math

BEND = 0.05             # m: the bend's radius at the room's side, in a corner
STEP = math.radians(7.5)        # a bend's pieces
KEEP = 0.15             # m: a face this short is moved whole, never cut


class Leg:
    """A wall's face as one walks along it with the room on the LEFT:
    ``at(s, t)`` the point ``s`` along it, ``t`` into the room."""

    def __init__(self, seg, half: float, side: float) -> None:
        self.kind = seg.kind
        if seg.kind == "line":
            self.L = seg.L
            self.u = (seg.u[0] * side, seg.u[1] * side)
            self.n = (-self.u[1], self.u[0])
            p = seg.p0 if side > 0 else seg.at(1.0)
            self.o = (p[0] + self.n[0] * half, p[1] + self.n[1] * half)
            self.k = 1.0
        else:
            self.C = seg.C
            self.d = seg.d * side           # +1: turning left, to the room
            self.R = max(seg.r - self.d * half, 0.05)
            self.th0 = seg.th0 if side > 0 else seg.th0 + seg.sweep
            self.L = abs(seg.sweep) * self.R
            self.k = self.R / seg.r         # (a place along its centre line)

    def th(self, s: float) -> float:
        return self.th0 + self.d * s / self.R

    def at(self, s: float, t: float = 0.0) -> tuple:
        if self.kind == "line":
            return (self.o[0] + self.u[0] * s + self.n[0] * t,
                    self.o[1] + self.u[1] * s + self.n[1] * t)
        a, r = self.th(s), self.R - self.d * t
        return (self.C[0] + r * math.cos(a), self.C[1] + r * math.sin(a))

    def ways(self, s: float) -> tuple:
        """(along it, into the room) at ``s`` — unit, in plan."""
        if self.kind == "line":
            return self.u, self.n
        a = self.th(s)
        u = (-math.sin(a) * self.d, math.cos(a) * self.d)
        return u, (-u[1], u[0])

    def read(self, p, near: float | None = None) -> tuple:
        """(s, t) of a point; ``near``: the turn of a round wall meant."""
        if self.kind == "line":
            v = (p[0] - self.o[0], p[1] - self.o[1])
            return (v[0] * self.u[0] + v[1] * self.u[1],
                    v[0] * self.n[0] + v[1] * self.n[1])
        v = (p[0] - self.C[0], p[1] - self.C[1])
        s = (math.atan2(v[1], v[0]) - self.th0) * self.d * self.R
        turn = 2 * math.pi * self.R
        mid = self.L / 2 if near is None else near
        s -= round((s - mid) / turn) * turn
        return s, (self.R - math.hypot(*v)) * self.d

    def cuts(self, a: float, b: float) -> list:
        """Where a long face bends between ``a`` and ``b``."""
        if self.kind == "line":
            return []
        w = self.R * STEP
        return [k * w for k in range(math.ceil(a / w), math.floor(b / w) + 1)]

    def band(self, a: float, b: float, t0: float, t1: float) -> list:
        """The outline of what lies between two distances off the face."""
        ss = [a, *[s for s in self.cuts(a, b) if a < s < b], b]
        return [self.at(s, t0) for s in ss] + [
            self.at(s, t1) for s in reversed(ss)]


def meet(a: Leg, b: Leg):
    """Two straight faces' corner, walking ``a`` then ``b``: (s on a, s on
    b, how much one turns — + to the left: a corner of the room; − round
    an outer one). None: no corner to speak of."""
    if a.kind != "line" or b.kind != "line":
        return None
    den = a.u[0] * b.u[1] - a.u[1] * b.u[0]
    dot = a.u[0] * b.u[0] + a.u[1] * b.u[1]
    turn = math.atan2(den, dot)
    if not math.radians(20) <= abs(turn) <= math.radians(150):
        return None
    d = (b.o[0] - a.o[0], b.o[1] - a.o[1])
    s = (d[0] * b.u[1] - d[1] * b.u[0]) / den
    q = a.at(s)
    return s, b.read(q)[0], turn


class Path:
    """One or two legs, for a track ``t`` off the walls. A place is ``x``
    along the faces unfolded (the first one's own ``s``, the second's going
    on from the corner) or ``s`` along the track — shorter, or longer,
    round the corner; ``s_of`` goes from one to the other."""

    def __init__(self, legs: list, corner=None, t: float = 0.1,
                 out: float = 0.09, room: float = 1e9) -> None:
        self.legs, self.corner, self.t = legs, corner, t
        if corner is None:
            return
        self.x0, self.y0, self.turn = corner
        tan = math.tan(abs(self.turn) / 2)
        if self.turn > 0:
            # (its bend clears what hangs ``out`` before the track; short
            # walls: tighter)
            self.D = max(min(t + out + BEND, room / tan), t + 0.03)
            self.T = self.D * tan
            self.arc = (self.D - t) * self.turn
        else:
            self.D, self.T, self.arc = 0.0, 0.0, t * -self.turn
        self.a = self.x0 - self.T                   # the bend, along it
        self.b = self.a + self.arc
        self.back = self.x0 + self.T - self.b       # (s = x − back after it)

    def s_of(self, x: float) -> float:
        if self.corner is None or x <= self.a:
            return x
        if x >= self.x0 + self.T:
            return x - self.back
        return self.a + (x - self.a) * self.arc / max(2 * self.T, 1e-9)

    def _bend(self, s: float) -> tuple:
        """(the bend's centre, how far it has turned at ``s``)."""
        A = self.legs[0]
        q = A.at(self.a, self.D)
        return q, self.turn * (s - self.a) / self.arc

    def ways(self, s: float) -> tuple:
        if self.corner is None or s <= self.a:
            return self.legs[0].ways(s)
        if s >= self.b:
            return self.legs[1].ways(0.0)
        _q, th = self._bend(s)
        u = self.legs[0].u
        c, k = math.cos(th), math.sin(th)
        u = (u[0] * c - u[1] * k, u[0] * k + u[1] * c)
        return u, (-u[1], u[0])

    def at(self, s: float, t: float = 0.0) -> tuple:
        if self.corner is None or s <= self.a:
            return self.legs[0].at(s, t)
        if s >= self.b:
            return self.legs[1].at(s + self.back - self.x0 + self.y0, t)
        q, _th = self._bend(s)
        _u, n = self.ways(s)
        return (q[0] + n[0] * (t - self.D), q[1] + n[1] * (t - self.D))

    def cuts(self, a: float, b: float) -> list:
        if self.corner is None:
            return self.legs[0].cuts(a, b)
        k = max(2, math.ceil(abs(self.turn) / STEP))
        return [s for s in (self.a + self.arc * i / k for i in range(k + 1))
                if a < s < b]

    @property
    def straight(self) -> bool:
        return self.corner is None and self.legs[0].kind == "line"


def _clip(loop: list, s: float, keep: float) -> list:
    """The part of a face before (``keep`` −1) / after (+1) ``s``."""
    out = []
    for p, q in zip(loop, loop[1:] + loop[:1]):
        dp, dq = (p[0] - s) * keep, (q[0] - s) * keep
        if dp >= 0:
            out.append(p)
        if (dp > 0 > dq) or (dp < 0 < dq):
            f = dp / (dp - dq)
            out.append((s, p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f))
    return out


def laid(faces: list, path) -> list:
    """Straight faces (s, t, z) on ``path`` (a ``Path``, a ``Leg``), in the
    model. A long one is cut where the track bends, no line drawn at the
    cuts; a short one (a fold, a vane, a ring) is moved as it is."""
    out = []
    for i, f in enumerate(faces):
        lp = [tuple(q) for q in f["loop"]]
        lo, hi = min(q[0] for q in lp), max(q[0] for q in lp)
        pieces = [lp]
        if hi - lo > KEEP:
            at = path.cuts(lo + 1e-4, hi - 1e-4)
            if at:
                pieces, rest = [], lp
                for s in at:
                    pieces.append(_clip(rest, s, -1.0))
                    rest = _clip(rest, s, 1.0)
                pieces.append(rest)
        many = len(pieces) > 1
        for p in pieces:
            if len(p) < 3:
                continue
            g = dict(f, loop=[(*path.at(s, t), z) for s, t, z in p])
            if many and not f["soft"]:
                g["soft"] = ("bent", i)        # (one face: no line inside)
            out.append(g)
    return out
