# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A ROOF'S SLOPES — one answer for every kind (PLANO_TELHADOS_2.md, R0 —
05/12/2026, his go: «pode começar direto pelo código»).

Everything that goes ON a roof (its glass, an opening, a gutter, a solar
panel, a wall standing on it) asks the same question: which are this
roof's slopes, where is each one, how high is it at a point? Each kind
builds its faces its own way (a swept section, four loops, the straight
skeleton); here the slopes are read back from those faces — the UNDERSIDE
of the roof built solid (no layers, no rafters) — so no kind is touched
and a kind made later has them for free.

A ``Plane``:
    poly   the slope's underside seen from above (shapely, plan metres);
    abc    its plane z = a·x + b·y + c (the underside);
    dz     the roof's thickness measured upright (top = underside + dz);
    angle  its slope, degrees (0: a flat roof);
    up     the unit plan direction it rises to (a flat one: (0, 1));
    frame  (P, out_dir) of the slope: s along its eaves, z up the slope,
           c across it (outward = up) — ``patterns.faces`` takes it.
Pure geometry: ``structure`` and the elements on a roof call it."""
from __future__ import annotations

import math

#: a face this close to vertical is not a slope (a fascia, a gable cap)
UPRIGHT = 0.04


class Plane:
    __slots__ = ("poly", "abc", "dz", "angle", "up", "origin", "index",
                 "_hit")

    def __init__(self, poly, abc, dz, origin, index=0):
        self.poly = poly
        self.abc = abc
        a, b, _c = abc
        g = math.hypot(a, b)
        self.angle = math.degrees(math.atan(g))
        self.up = (a / g, b / g) if g > 1e-9 else (0.0, 1.0)
        self.dz = dz
        self.origin = origin
        self.index = index
        self._hit = None

    def hit(self):
        """Its outline a hair wider (1e-6, so an edge point is in),
        PREPARED — built once, not at every point tested (PLANO_TEMPO_REAL
        item 7, 11/12/2026: the downpipes test hundreds of points)."""
        if self._hit is None:
            from shapely.prepared import prep
            self._hit = prep(self.poly.buffer(1e-6))
        return self._hit

    def __getstate__(self):
        # (a prepared geometry cannot be copied: a copy prepares its own)
        return {k: getattr(self, k) for k in self.__slots__ if k != "_hit"}

    def __setstate__(self, st):
        for k, v in st.items():
            setattr(self, k, v)
        self._hit = None

    def z(self, x: float, y: float) -> float:
        """The underside's height at (x, y)."""
        a, b, c = self.abc
        return a * x + b * y + c

    def axes(self):
        """(e1, e2, n): along the eaves (level), up the slope, outward —
        right-handed (e1 × e2 = n)."""
        a, b, _c = self.abc
        g = math.hypot(a, b)
        ah, bh = self.up
        k = 1.0 / math.sqrt(1.0 + g * g)
        e1 = (bh, -ah, 0.0)
        e2 = (ah * k, bh * k, g * k)
        n = (-ah * g * k, -bh * g * k, k)
        return e1, e2, n

    def frame(self, lift: float = 0.0):
        """(P, out_dir) of the slope, ``lift`` metres over its underside
        (across it): P(s, c, z) → world; s along the eaves, z up the
        slope, both from ``origin``."""
        e1, e2, n = self.axes()
        ox, oy = self.origin
        o = (ox, oy, self.z(ox, oy))

        def P(s, c, z):
            cc = c + lift
            return tuple(o[i] + s * e1[i] + z * e2[i] + cc * n[i]
                         for i in range(3))

        def out_dir(ds, dz, dc):
            return tuple(ds * e1[i] + dz * e2[i] + dc * n[i]
                         for i in range(3))
        return P, out_dir

    def local(self, x: float, y: float) -> tuple:
        """(s, z) on the slope of the plan point (x, y) taken up onto it."""
        e1, e2, _n = self.axes()
        ox, oy = self.origin
        p = (x - ox, y - oy, self.z(x, y) - self.z(ox, oy))
        return (sum(p[i] * e1[i] for i in range(3)),
                sum(p[i] * e2[i] for i in range(3)))

    def local_poly(self):
        """The slope's outline in its own (s, z) — true size."""
        from shapely.geometry import Polygon
        from shapely.ops import transform

        def f(x, y, z=None):
            got = [self.local(px, py) for px, py in zip(x, y)]
            return tuple(g[0] for g in got), tuple(g[1] for g in got)
        try:
            return transform(f, self.poly).buffer(0)
        except Exception:  # noqa: BLE001
            return Polygon()


def solid_of(r: dict) -> dict:
    """The roof as a plain solid: no layers, no rafters, no covering of
    its own — the faces the slopes are read from."""
    return {k: v for k, v in r.items()
            if k not in ("layers", "frame", "_hide", "cover", "_parts",
                         "_count", "pcov", "mslopes", "mribs")}


def _newell(loop):
    nx = ny = nz = 0.0
    k = len(loop)
    for i in range(k):
        a, b = loop[i], loop[(i + 1) % k]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return nx, ny, nz


def from_faces(faces, colors, dz_of=None) -> list:
    """The slopes under these faces: every face of one of ``colors``
    looking DOWN (its underside), the coplanar ones merged. ``dz_of``
    (angle in degrees → thickness upright) gives each its ``dz``."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    keys = {tuple(round(v, 3) for v in c[:3]) for c in colors}
    groups: dict = {}
    for f in faces:
        c = f.get("color")
        if c is None or tuple(round(v, 3) for v in c[:3]) not in keys:
            continue
        if f.get("_nos"):          # its maker says: not a slope (R3 — a
            continue               # profile roof's ends and mitres)
        loop = f["loop"]
        nx, ny, nz = _newell(loop)
        m = math.sqrt(nx * nx + ny * ny + nz * nz)
        if m < 1e-12 or nz > -UPRIGHT * m:
            continue                           # upright, or looking up
        q = loop[0]
        abc = (-nx / nz, -ny / nz, (nx * q[0] + ny * q[1] + nz * q[2]) / nz)
        try:
            poly = Polygon([(p[0], p[1]) for p in loop],
                           [[(p[0], p[1]) for p in h]
                            for h in f.get("holes") or []]).buffer(0)
        except Exception:  # noqa: BLE001 — a face less
            continue
        if poly.is_empty or poly.area < 1e-6:
            continue
        key = tuple(round(v, 4) for v in abc)
        groups.setdefault(key, (abc, []))[1].append(poly)
    out = []
    for i, (abc, polys) in enumerate(sorted(
            groups.values(), key=lambda g: (round(g[0][2], 4),
                                            round(g[0][0], 4),
                                            round(g[0][1], 4)))):
        u = unary_union([p.buffer(1e-7, join_style=2) for p in polys])
        u = u.buffer(-1e-7, join_style=2)
        for g in getattr(u, "geoms", [u]):
            if g.geom_type != "Polygon" or g.area < 1e-6:
                continue
            ang = math.degrees(math.atan(math.hypot(abc[0], abc[1])))
            dz = dz_of(ang) if dz_of else 0.0
            pl = Plane(g, abc, dz, (0.0, 0.0), len(out))
            pl.origin = _eave_origin(pl)
            out.append(pl)
    return out


def _eave_origin(pl: Plane) -> tuple:
    """The slope's lowest corner, its leftmost seen from below — so s and
    z start at 0 on its eaves."""
    pts = list(pl.poly.exterior.coords)[:-1]
    lo = min(pl.z(x, y) for x, y in pts)
    low = [p for p in pts if pl.z(p[0], p[1]) < lo + 1e-6]
    e1, _e2, _n = pl.axes()
    return min(low, key=lambda p: p[0] * e1[0] + p[1] * e1[1])


#: the slopes already read, by the roof's FINGERPRINT (its solid record +
#: base + wall thickness): PLANO_TEMPO_REAL item 6 (11/12/2026) — a commit
#: asked for the same 46 roofs' slopes 786 times (4 s), the downpipes of
#: every roof reading every other roof. The planes depend on nothing else
#: (``_roof_faces`` is pure), so the same fingerprint, the same planes.
_MEMO: dict = {}
_MEMO_MAX = 600


def _fingerprint(solid: dict, base: float, wall_t: float):
    import json
    return (json.dumps(solid, sort_keys=True, default=repr),
            round(float(base), 9), round(float(wall_t), 9))


def roof_planes(r: dict, base: float, wall_t: float = 0.20) -> list:
    """[Plane] — the roof's slopes (a flat roof: one level «slope»), read
    from its faces built solid. [] when it makes none. (Remembered: a
    roof that did not change is not read again — a NEW list each time,
    the planes themselves shared: nobody changes a Plane.)"""
    if r.get("kind") == "canopy":
        return []          # (a canopy, R4: no slopes for roof windows, gutters)
    solid = solid_of(r)
    try:
        key = _fingerprint(solid, base, wall_t)
    except Exception:  # noqa: BLE001 — not to be fingerprinted: read it
        return _read(solid, r, base, wall_t)
    got = _MEMO.get(key)
    if got is None:
        got = _read(solid, r, base, wall_t)
        if len(_MEMO) >= _MEMO_MAX:
            _MEMO.clear()
        _MEMO[key] = got
    return list(got)


def _read(solid: dict, r: dict, base: float, wall_t: float) -> list:
    from . import structure as S
    faces = S._roof_faces(solid, base, wall_t)
    t = float(r.get("t", 0.20))

    def dz_of(ang):
        return t / math.cos(math.radians(ang))
    return from_faces(faces, (S.ROOF_COLOR, S.FLAT_COLOR), dz_of)


def roof_z_at(planes: list, x: float, y: float,
              top: bool = True) -> float | None:
    """The roof's height at (x, y): its top (``top``) or its underside —
    the highest slope over the point; None: not over the roof."""
    from shapely.geometry import Point
    p = Point(x, y)
    best = None
    for pl in planes:
        if pl.hit().contains(p):
            z = pl.z(x, y) + (pl.dz if top else 0.0)
            best = z if best is None else max(best, z)
    return best
