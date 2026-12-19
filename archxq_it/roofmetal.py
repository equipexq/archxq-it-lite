# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""METAL SHEETS on a roof (PLANO_TELHADOS_2 R3, lot 4 — 06/12/2026): the
same roof, metal on its slopes instead of tiles — every slope («Covering:
Metal sheet»), or some of them: a MIXED roof, tiles on one slope and
sheets on another (Marec #78) — and a profile roof's slopes one by one
(``pcov`` "metal", roofprofile.py).

By default only their look: their faces get a colour of their own, the
«Metal sheets» material part (a corrugated texture in the Pro) — light,
any size of roof. «Real ribs»: the sheets themselves, their ribs built
over the slope — for a close-up (corrugated or trapezoidal).

The record (a roof):
    cover    "metal": every slope of sheets
    mslopes  [side, …] with a solid covering: the slopes falling to these
             sides of its outline (``corners``) are metal — a mixed roof
    mribs    True: real ribs, not only the look
    msheet   "corrugated" | "trapezoid": the ribs' profile
Pure geometry, in the Lite too (it builds a Pro file's roofs)."""
from __future__ import annotations

import math

#: the kinds sheets go on (a flat roof is a slab; a hidden one has its own)
KINDS = ("gable", "hip", "shed", "butterfly", "mansard")
#: those with more than one slope: one can be tiles, another sheets
MIXED = ("gable", "hip", "butterfly", "mansard")
SHEETS = ("corrugated", "trapezoid")
#: one rib's profile across it: (pitch m, [(s, rise), …] over one pitch)
_CORR_P, _CORR_H = 0.0762, 0.018      # a 3" corrugation, 18 mm deep
_TRAP_P, _TRAP_H = 0.25, 0.04         # a 40 mm trapezoid every 250 mm
LIFT = 0.001                          # m: the sheet off the roof's top
STEPS = 6                             # a corrugation's facets


def _profile(sheet: str):
    if sheet == "trapezoid":
        p, h = _TRAP_P, _TRAP_H
        return p, [(0.0, 0.0), (0.08, 0.0), (0.11, h), (0.14, h),
                   (0.17, 0.0), (p, 0.0)]
    p, h = _CORR_P, _CORR_H
    return p, [(p * k / STEPS, h * (1 - math.cos(2 * math.pi * k / STEPS))
                / 2) for k in range(STEPS + 1)]


def clean(e: dict) -> dict:
    """The sheet keys of a roof as stored: {} when it has none."""
    e = e or {}
    if e.get("kind") not in KINDS and e.get("kind") != "profile":
        return {}
    out = {}
    whole = e.get("cover") == "metal" and e.get("kind") in KINDS
    if whole:
        out["cover"] = "metal"
    elif e.get("kind") in MIXED and e.get("cover") != "glass":
        n = len(e.get("corners") or [])
        sides = sorted({int(s) for s in e.get("mslopes") or []
                        if isinstance(s, (int, float)) and 0 <= int(s) < n})
        if sides:
            out["mslopes"] = sides
    if whole or out.get("mslopes") or (
            e.get("kind") == "profile"
            and "metal" in (e.get("pcov") or [])):
        if e.get("mribs"):
            out["mribs"] = True
            out["msheet"] = e.get("msheet") if e.get("msheet") in SHEETS \
                else SHEETS[0]
    return out


def any_metal(r: dict) -> bool:
    """Some slope of sheets."""
    if r.get("kind") == "profile":
        return "metal" in (r.get("pcov") or [])
    return r.get("kind") in KINDS and (r.get("cover") == "metal"
                                       or bool(r.get("mslopes")))


def _outline(r: dict):
    """The roof's outline, counter-clockwise, and each side's outward
    normal — side i from corner i to corner i + 1 (as stored: the
    sides' numbers are the record's)."""
    pts = [tuple(map(float, p)) for p in r.get("corners") or []]
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1]
               - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2
    sg = 1.0 if area > 0 else -1.0
    out = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        L = math.dist(a, b) or 1.0
        # outward: to the right of a → b on a counter-clockwise outline
        out.append((a, b, (sg * (b[1] - a[1]) / L, -sg * (b[0] - a[0]) / L)))
    return out


def side_of(pl, r: dict):
    """The side of the roof's outline a slope belongs to — the side its
    eaves (or, for a butterfly's, its high edge) run along: parallel to
    it, the nearest. None: none."""
    from shapely.geometry import LineString
    c = pl.poly.representative_point()
    best = None
    for i, (a, b, n) in enumerate(_outline(r)):
        if abs(n[0] * pl.up[0] + n[1] * pl.up[1]) < 0.9:
            continue
        d = LineString([a, b]).distance(c)
        if best is None or d < best[0]:
            best = (d, i)
    return None if best is None else best[1]


def metal_sides(r: dict) -> set | None:
    """The sides whose slopes are sheets — None: every slope."""
    if r.get("cover") == "metal":
        return None
    return set(r.get("mslopes") or [])


def apply(r: dict, faces: list, base: float, wall_t: float = 0.20) -> list:
    """The roof's faces with its sheets: its metal slopes' faces in the
    sheets' colour (a profile roof made them so) — an upright face across
    two slopes (a gable's end) cut where they part — and their ribs on
    the sheets' top faces when it has «Real ribs»."""
    from . import roofplanes as RP
    from . import structure as S
    if not any_metal(r):
        return faces
    if r.get("kind") != "profile":
        roof_c = _rgb(S.ROOF_COLOR)
        sides = metal_sides(r)
        if sides is None:
            for f in faces:
                if _rgb(f["color"]) == roof_c:
                    f["color"] = S.METAL_COLOR
        else:
            planes = RP.roof_planes(r, base, wall_t)
            metal = [pl for pl in planes if side_of(pl, r) in sides]
            if not metal:
                return faces
            got = []
            for f in faces:
                if _rgb(f["color"]) != roof_c:
                    got.append(f)
                    continue
                got += _mixed(f, planes, metal, S.METAL_COLOR)
            faces = got
    if r.get("mribs"):
        sheet = r.get("msheet", SHEETS[0])
        mc = _rgb(S.METAL_COLOR)
        more = []
        for f in faces:
            if _rgb(f["color"]) == mc:
                more += ribs_on(f, sheet)
        faces = faces + more
    return faces


def _rgb(c):
    return tuple(round(v, 3) for v in c[:3])


def _unit(v):
    m = math.sqrt(sum(x * x for x in v))
    return tuple(x / m for x in v) if m > 1e-12 else None


def _normal(loop):
    nx = ny = nz = 0.0
    k = len(loop)
    for i in range(k):
        a, b = loop[i], loop[(i + 1) % k]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return _unit((nx, ny, nz))


def _mixed(f: dict, planes: list, metal: list, color) -> list:
    """One tile-coloured face of a mixed roof: in the sheets' colour when
    it is over a metal slope — an upright one across slopes of both (a
    gable's end) in pieces, each over its slope."""
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.geometry.polygon import orient
    loop = f["loop"]
    n = _normal(loop)
    if n is None:
        return [f]
    if abs(n[2]) > 0.05:                       # a slope's top / underside
        p = Point(sum(q[0] for q in loop) / len(loop),
                  sum(q[1] for q in loop) / len(loop))
        near = min(planes, key=lambda pl: pl.poly.distance(p))
        return [dict(f, color=color)] if near in metal else [f]
    # upright: along its foot u (level), up z
    u = _unit((-n[1], n[0], 0.0))
    o = loop[0]

    def uz(q):
        return ((q[0] - o[0]) * u[0] + (q[1] - o[1]) * u[1], q[2])
    try:
        poly = Polygon([uz(q) for q in loop],
                       [[uz(q) for q in h] for h in f.get("holes") or []])
    except Exception:  # noqa: BLE001
        return [f]
    us = [c[0] for c in poly.exterior.coords]
    lo, hi = min(us), max(us)
    line = LineString([(o[0] + u[0] * (lo - 1), o[1] + u[1] * (lo - 1)),
                       (o[0] + u[0] * (hi + 1), o[1] + u[1] * (hi + 1))])
    cuts = []                                  # (u0, u1, metal?)
    for pl in planes:
        seg = pl.poly.buffer(1e-4).intersection(line)
        for g in getattr(seg, "geoms", [seg]):
            if g.is_empty or g.length < 1e-6:
                continue
            a = [((c[0] - o[0]) * u[0] + (c[1] - o[1]) * u[1])
                 for c in g.coords]
            cuts.append((min(a), max(a), pl in metal))
    if not cuts or all(m for _a, _b, m in cuts) or \
            not any(m for _a, _b, m in cuts):
        return [dict(f, color=color)] if cuts and cuts[0][2] else [f]
    # each slope's stretch, side by side: the bounds between them halfway
    # through their (tolerance's) overlap; the ends open
    cuts = [list(c) for c in sorted(cuts)]
    for i in range(1, len(cuts)):
        mid = (cuts[i - 1][1] + cuts[i][0]) / 2
        cuts[i - 1][1] = cuts[i][0] = mid
    cuts[0][0], cuts[-1][1] = lo - 1, hi + 1
    z0, z1 = poly.bounds[1] - 1, poly.bounds[3] + 1
    out = []
    for a, b, m in cuts:
        piece = poly.intersection(box(a, z0, b, z1))
        for g in getattr(piece, "geoms", [piece]):
            if g.geom_type != "Polygon" or g.area < 1e-8:
                continue
            g = orient(g, 1.0)
            # (back to 3-D: its own way round, as the face was)
            pts = [(o[0] + u[0] * s, o[1] + u[1] * s, z)
                   for s, z in list(g.exterior.coords)[:-1]]
            if _normal(pts) is not None and sum(
                    _normal(pts)[i] * n[i] for i in range(3)) < 0:
                pts.reverse()
            out.append(dict(f, loop=pts, holes=[],
                            color=color if m else f["color"]))
    return out or [f]


def ribs_on(f: dict, sheet: str) -> list:
    """The sheet over one top face of sheets: its ribs up the slope, side
    by side along its eaves (their phase the same on every face of the
    slope), 1 mm over it — strips clipped to the face."""
    from shapely.geometry import Polygon, box
    from shapely.geometry.polygon import orient
    from . import structure as S
    loop = f["loop"]
    n = _normal(loop)
    if n is None or n[2] < 0.05:
        return []                  # (an underside, an upright face: none)
    e1 = _unit((-n[1], n[0], 0.0)) or (1.0, 0.0, 0.0)
    e2 = (n[1] * e1[2] - n[2] * e1[1], n[2] * e1[0] - n[0] * e1[2],
          n[0] * e1[1] - n[1] * e1[0])

    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    c0 = dot(loop[0], n) + LIFT
    try:
        region = Polygon([(dot(q, e1), dot(q, e2)) for q in loop],
                         [[(dot(q, e1), dot(q, e2)) for q in h]
                          for h in f.get("holes") or []]).buffer(0)
    except Exception:  # noqa: BLE001
        return []
    if region.is_empty or region.area < 1e-6:
        return []
    p, prof = _profile(sheet)
    s0, z0, s1, z1 = region.bounds
    out = []
    k = math.floor(s0 / p)
    while k * p < s1:
        for (a, ca), (b, cb) in zip(prof, prof[1:]):
            sa, sb = k * p + a, k * p + b
            if sb <= s0 or sa >= s1 or sb - sa < 1e-6:
                continue
            piece = region.intersection(box(sa, z0 - 1, sb, z1 + 1))
            for g in getattr(piece, "geoms", [piece]):
                if g.geom_type != "Polygon" or g.area < 1e-7:
                    continue
                g = orient(g, 1.0)
                loop3 = []
                for s, z in list(g.exterior.coords)[:-1]:
                    c = c0 + ca + (cb - ca) * (s - sa) / (sb - sa)
                    loop3.append(tuple(e1[i] * s + e2[i] * z + n[i] * c
                                       for i in range(3)))
                if len(loop3) >= 3:
                    # (soft: a corrugation reads as one wave; a
                    # trapezoid's folds, over 50°, stay drawn)
                    out.append({"loop": loop3, "holes": [],
                                "color": S.METAL_RIB_COLOR, "_nos": True,
                                "soft": True, "attrs": {"rib": True}})
        k += 1
    return out


def hit_side(r: dict, base: float, ray, wall_t: float = 0.20):
    """(side, plane) of the slope the ray (origin, direction) meets first
    on the roof's top — None. A roof of sheets' own (a mixed roof)."""
    from shapely.geometry import Point
    from . import roofplanes as RP
    (ox, oy, oz), (dx, dy, dz) = ray
    best = None
    for pl in RP.roof_planes(r, base, wall_t):
        a, b, c = pl.abc
        c = c + pl.dz                         # its top
        den = dz - a * dx - b * dy
        if abs(den) < 1e-12:
            continue
        k = (a * ox + b * oy + c - oz) / den
        if k <= 0:
            continue
        x, y = ox + dx * k, oy + dy * k
        if not pl.poly.buffer(1e-6).contains(Point(x, y)):
            continue
        if best is None or k < best[0]:
            best = (k, pl)
    if best is None:
        return None
    return side_of(best[1], r), best[1]


def toggled(r: dict, side: int, metal: bool, every: set) -> dict:
    """The roof with the slopes on ``side`` of sheets (``metal``) or tiles
    — ``every``: the sides its slopes fall to (``all_sides``). Every
    slope sheets: «Covering: Metal sheet»; none: solid again."""
    if r.get("cover") == "metal":
        now = set(every)
    else:
        now = set(r.get("mslopes") or [])
    if metal:
        now.add(side)
    else:
        now.discard(side)
    new = {k: v for k, v in r.items() if k not in ("mslopes",)}
    if new.get("cover") == "metal":
        new.pop("cover")
    if now and every and set(every) <= now:
        new["cover"] = "metal"               # (every slope: the whole roof)
    elif now:
        new["mslopes"] = sorted(now)
    if not now:
        new.pop("mribs", None)
        new.pop("msheet", None)
    return new


def all_sides(r: dict, base: float, wall_t: float = 0.20) -> set:
    """The sides some slope of the roof falls to."""
    from . import roofplanes as RP
    got = set()
    for pl in RP.roof_planes(r, base, wall_t):
        s = side_of(pl, r)
        if s is not None:
            got.add(s)
    return got


def settled(r: dict, base: float, wall_t: float = 0.20) -> dict:
    """``mslopes`` covering every slope: «Covering: Metal sheet»."""
    if r.get("mslopes") and all_sides(r, base, wall_t) <= set(
            r["mslopes"]):
        new = {k: v for k, v in r.items() if k != "mslopes"}
        new["cover"] = "metal"
        return new
    return r


def count(r: dict, faces: list) -> float:
    """The sheets' area along the slopes, m² (their faces turned up)."""
    from . import structure as S
    mc = tuple(round(v, 3) for v in S.METAL_COLOR[:3])
    total = 0.0
    for f in faces:
        if tuple(round(v, 3) for v in f["color"][:3]) != mc:
            continue
        loop = f["loop"]
        nx = ny = nz = 0.0
        m = len(loop)
        for i in range(m):
            a, b = loop[i], loop[(i + 1) % m]
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        area = math.sqrt(nx * nx + ny * ny + nz * nz) / 2
        if area > 1e-9 and nz / (2 * area) > 0.05:
            total += area
    return total
