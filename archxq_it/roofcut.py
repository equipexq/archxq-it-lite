# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""OPENINGS IN A ROOF — R1 of PLANO_TELHADOS_2.md (05/12/2026, his go:
«pode continuar na ordem que você desejar»).

Two ways, two uses:

* an OPENING drawn in plan (``holes``, as a slab's): cut straight DOWN
  through every slope under it — a light well, a chimney's way, an
  atrium. Round it, if asked, a CURB (an upstand) and its FILL: open, a
  flat glass, a dome or a pyramid of glass (a flat roof's skylight).
* a ROOF WINDOW (``rwin``) lying IN a slope: its width along the eaves,
  its length up the slope — the market's sizes —, cut square to the
  slope, its frame and glass a few centimetres over the roof.

One engine for both, for EVERY roof the program makes (any kind, in
layers, framed, on trusses): the faces the roof already has are cut by a
prism — upright for an opening, square to the slope for a window — and
the cut is CLOSED where it passes through something solid: on each side of
the opening the section of what it cut, each part in its own colour (the
layers, the rafters). Where it cuts rafters, a TRIMMER (a header) is
laid across them on each side, as on site. Trusses are never cut: an
opening running into one is refused at the drawing, with the reason, and
a truss still there later stays whole (the technical measure rules).

The record (``model``), all optional:
    holes  [[x, y], …]  the openings in plan (as a slab's)
    hfill  "open" | "flat" | "dome" | "pyramid"   what fills them
    hcurb  m, the curb's height over the roof (0: none)
    hfc    the skylights' frame colour (``curtain.FRAMES``)
    hgc    … their glass (``curtain.GLASSES``)
    rwin   [{"x", "y" (its middle, in plan, on the slope), "w" (along
           the eaves), "l" (up the slope), "fc", "gc"}]
Pure geometry (no Qt): the Lite builds a Pro file's roofs with it."""
from __future__ import annotations

import math
from collections import Counter

from . import curtain as CW

FILLS = ("open", "flat", "dome", "pyramid")
#: roof windows as the market sells them: width × length (m)
WINDOW_SIZES = ((0.55, 0.78), (0.66, 1.18), (0.78, 0.98), (0.78, 1.18),
                (0.94, 1.40), (1.14, 1.18))
DEFAULTS = {"hfill": "flat", "hcurb": 0.15, "hfc": "white", "hgc": "clear"}
WIN_DEFAULTS = {"w": 0.78, "l": 1.18, "fc": "dark", "gc": "clear"}
CURB_T = 0.10            # m, a curb's wall
FRAME_W = 0.06           # m, a skylight's / a roof window's frame
FRAME_H = 0.06           # m, a skylight's frame over its curb
WIN_UP = 0.07            # m, a roof window's frame over the roof's top
FLASH = 0.05             # m, its flashing round it, over the roof
GLASS_T = 0.012          # m
EPS = 0.001              # m, nothing coplanar
EDGE = 0.10              # m, a roof window kept off its slope's edges
#: a roof window cuts what lies this near its slope, across it (m: under
#: its underside, over its top) — never the other slope far below
BAND = (-0.80, 0.60)
TRUSS_WHY = "It runs into a truss — move it, or space the trusses wider"
GLASS_WHY = ("A glass roof lets the light in already — make it Solid for "
             "an opening or a roof window")


def _clamp(v, lo, hi, d):
    try:
        return min(max(float(v), lo), hi)
    except (TypeError, ValueError):
        return d


def _area(pts) -> float:
    return sum(a[0] * b[1] - b[0] * a[1]
               for a, b in zip(pts, pts[1:] + pts[:1])) / 2.0


def clean(e: dict) -> dict:
    """The openings' / roof windows' keys of a roof record, kept in range
    — {} when it has none."""
    out: dict = {}
    hs = []
    for h in e.get("holes") or []:
        try:
            pts = [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in h]
        except (TypeError, ValueError, IndexError):
            continue
        if len(pts) >= 3 and abs(_area(pts)) > 0.01:
            hs.append(pts)
    if hs:
        out["holes"] = hs
        out["hfill"] = e.get("hfill") if e.get("hfill") in FILLS \
            else DEFAULTS["hfill"]
        out["hcurb"] = round(_clamp(e.get("hcurb", DEFAULTS["hcurb"]),
                                    0.0, 1.0, DEFAULTS["hcurb"]), 4)
        out["hfc"] = e.get("hfc") if e.get("hfc") in CW.FRAMES \
            else DEFAULTS["hfc"]
        out["hgc"] = e.get("hgc") if e.get("hgc") in CW.GLASSES \
            else DEFAULTS["hgc"]
    ws = []
    for w in e.get("rwin") or []:
        try:
            ws.append({
                "x": round(float(w["x"]), 4), "y": round(float(w["y"]), 4),
                "w": round(_clamp(w.get("w"), 0.30, 3.0, 0.78), 4),
                "l": round(_clamp(w.get("l"), 0.30, 3.0, 1.18), 4),
                "fc": w.get("fc") if w.get("fc") in CW.FRAMES
                else WIN_DEFAULTS["fc"],
                "gc": w.get("gc") if w.get("gc") in CW.GLASSES
                else WIN_DEFAULTS["gc"]})
        except (TypeError, ValueError, KeyError):
            continue
    if ws:
        out["rwin"] = ws
    # its CHIMNEYS (R5 lot 2, 07/12/2026 — roofchim.py)
    from . import roofchim as CH
    cs = CH.clean(e.get("chim"))
    if cs:
        out["chim"] = cs
    # its DORMERS (R5 lot 3, 07/12/2026 — roofdormer.py)
    from . import roofdormer as DM
    ds = DM.clean(e.get("dorm"))
    if ds:
        out["dorm"] = ds
    # its SOLAR PANELS (R7 lot 1, 08/12/2026 — roofsolar.py)
    from . import roofsolar as SO
    ss = SO.clean(e.get("sol"))
    if ss:
        out["sol"] = ss
    return out


KEYS = ("holes", "hfill", "hcurb", "hfc", "hgc", "rwin", "chim", "dorm",
        "sol")


def has_cuts(r: dict) -> bool:
    return bool(r.get("holes") or r.get("rwin") or r.get("chim")
                or r.get("dorm") or r.get("sol"))


# ── vectors ───────────────────────────────────────────────────────────────

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(a):
    m = math.sqrt(_dot(a, a))
    return (a[0] / m, a[1] / m, a[2] / m) if m > 1e-15 else (0.0, 0.0, 0.0)


def _newell(loop):
    nx = ny = nz = 0.0
    k = len(loop)
    for i in range(k):
        a, b = loop[i], loop[(i + 1) % k]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return nx, ny, nz


def _key(c):
    return None if c is None else tuple(round(v, 3) for v in c[:3])


# A FRAME (O, u, v, d): a point and three unit axes, right-handed; the
# opening's outline lies in (u, v), the cut runs along d.
PLAN = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _uvh(fr, p):
    o, u, v, d = fr
    q = _sub(p, o)
    return _dot(q, u), _dot(q, v), _dot(q, d)


def _xyz(fr, a, b, h):
    o, u, v, d = fr
    return tuple(o[i] + a * u[i] + b * v[i] + h * d[i] for i in range(3))


def _polys(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


def _lines(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g]
    return [x for x in getattr(g, "geoms", [])
            if x.geom_type == "LineString"]


def _face(color, want, ext, holes, like=None) -> dict:
    """A face of loop ``ext`` (holes ``holes``) turned to look along
    ``want``; its other keys as ``like``'s."""
    if _dot(_newell(ext), want) < 0:
        ext = list(reversed(ext))
    hs = []
    for h in holes:
        if len(h) >= 3:
            hs.append(h if _dot(_newell(h), want) < 0 else list(reversed(h)))
    f = {k: v for k, v in (like or {}).items()
         if k not in ("loop", "holes", "color")}
    f.update(loop=ext, holes=hs, color=color)
    return f


# ── the cut ───────────────────────────────────────────────────────────────

def _cut_face(f, hole, hb, fr, band):
    """[faces]: face ``f`` less the prism of ``hole`` along the frame's d
    — [f] untouched when it misses it."""
    from shapely.geometry import LineString, Polygon, box
    from shapely.ops import unary_union
    loop = f["loop"]
    holes = f.get("holes") or []
    n = _unit(_newell(loop))
    if n == (0.0, 0.0, 0.0):
        return [f]
    _o, _u, _v, d = fr
    nd = _dot(n, d)
    pts = [_uvh(fr, p) for p in loop]
    if abs(nd) > 0.02:
        # facing the cut: its outline seen along d, less the hole, lifted
        # back onto its own plane
        if max(p[0] for p in pts) < hb[0] or min(p[0] for p in pts) > hb[2] \
                or max(p[1] for p in pts) < hb[1] \
                or min(p[1] for p in pts) > hb[3]:
            return [f]
        try:
            poly = Polygon([p[:2] for p in pts],
                           [[_uvh(fr, q)[:2] for q in h] for h in holes])
            if not poly.is_valid:
                poly = poly.buffer(0)
        except Exception:  # noqa: BLE001 — a face we cannot read: kept
            return [f]
        if poly.intersection(hole).area < 1e-9:
            return [f]
        q = loop[0]

        def h_at(a, b):
            return _dot(n, _sub(q, _xyz(fr, a, b, 0.0))) / nd
        if band is not None:
            c = poly.intersection(hole).representative_point()
            if not band[0] <= h_at(c.x, c.y) <= band[1]:
                return [f]
        out = []
        for g in _polys(poly.difference(hole)):
            if g.area < 1e-8:
                continue
            ext = [_xyz(fr, a, b, h_at(a, b))
                   for a, b in list(g.exterior.coords)[:-1]]
            hs = [[_xyz(fr, a, b, h_at(a, b)) for a, b in list(r.coords)[:-1]]
                  for r in g.interiors]
            out.append(_face(f["color"], n, ext, hs, f))
        return out
    # along the cut (an upright face, for an upright cut): in its own
    # (s, h), less the strips where its line crosses the hole
    w = _unit(_cross(n, d))
    q0 = loop[0]

    def sh(p):
        r = _sub(p, q0)
        return _dot(r, w), _dot(r, d)
    p2 = [sh(p) for p in loop]
    s0, s1 = min(p[0] for p in p2), max(p[0] for p in p2)
    if s1 - s0 < 1e-9:
        return [f]
    a0 = _uvh(fr, q0)
    wuv = (_dot(w, _u), _dot(w, _v))
    seg = LineString([(a0[0] + s0 * wuv[0], a0[1] + s0 * wuv[1]),
                      (a0[0] + s1 * wuv[0], a0[1] + s1 * wuv[1])])
    if not seg.intersects(hole):
        return [f]
    ivs = []
    for g in _lines(seg.intersection(hole)):
        ss = [(x - a0[0]) * wuv[0] + (y - a0[1]) * wuv[1] for x, y in g.coords]
        if max(ss) - min(ss) > 1e-6:
            ivs.append((min(ss), max(ss)))
    if not ivs:
        return [f]
    h0 = min(p[1] for p in p2) - 1.0
    h1 = max(p[1] for p in p2) + 1.0
    if band is not None:
        h0, h1 = band[0] - a0[2], band[1] - a0[2]
    try:
        poly = Polygon(p2, [[sh(q) for q in h] for h in holes])
        if not poly.is_valid:
            poly = poly.buffer(0)
    except Exception:  # noqa: BLE001
        return [f]
    rest = poly.difference(unary_union([box(a, h0, b, h1) for a, b in ivs]))
    if rest.area > poly.area - 1e-9:
        return [f]
    out = []
    for g in _polys(rest):
        if g.area < 1e-8:
            continue

        def lift(s, h):
            return tuple(q0[i] + s * w[i] + h * d[i] for i in range(3))
        ext = [lift(*c) for c in list(g.exterior.coords)[:-1]]
        hs = [[lift(*c) for c in list(r.coords)[:-1]] for r in g.interiors]
        out.append(_face(f["color"], n, ext, hs, f))
    return out


def cut(faces, hole, fr, band=None, keep=()) -> list:
    """The faces less the prism of ``hole`` (a shapely polygon in the
    frame's (u, v)) along its d — what lies outside ``band`` (h along d),
    or wears a colour in ``keep``, untouched."""
    keepk = {_key(c) for c in keep}
    hb = hole.bounds
    out = []
    for f in faces:
        if keepk and _key(f.get("color")) in keepk:
            out.append(f)
            continue
        out.extend(_cut_face(f, hole, hb, fr, band))
    return out


# ── its sides closed: the section of what it cut ─────────────────────────

def _section(faces, a3, e3, d, keepk):
    """[(polygon in (s, h), its colour)] — the SOLID parts of the plane
    through ``a3`` spanned by ``e3`` (s) and ``d`` (h): where it crosses
    the closed bodies the faces make. Each region the faces' section lines
    close is solid when the nearest face seen from inside it looks away
    (its outside beyond), a hollow (a cavity between rafters) otherwise."""
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union
    m = _unit(_cross(e3, d))
    segs = []
    for f in faces:
        if keepk and _key(f.get("color")) in keepk:
            continue
        loop = f["loop"]
        n = _unit(_newell(loop))
        if n == (0.0, 0.0, 0.0) or abs(_dot(n, m)) > 0.9999:
            continue
        rings = [loop] + list(f.get("holes") or [])
        dist = [[_dot(_sub(p, a3), m) for p in r] for r in rings]
        if all(x > 1e-9 for ds in dist for x in ds) \
                or all(x < -1e-9 for ds in dist for x in ds):
            continue
        line = _unit(_cross(n, m))
        xs = []
        for r, ds in zip(rings, dist):
            k = len(r)
            for i in range(k):
                da, db = ds[i], ds[(i + 1) % k]
                if (da >= 0) != (db >= 0):
                    t = da / (da - db)
                    p, q = r[i], r[(i + 1) % k]
                    xs.append(tuple(p[j] + t * (q[j] - p[j])
                                    for j in range(3)))
        if len(xs) < 2:
            continue
        xs.sort(key=lambda x: _dot(x, line))
        n2 = (_dot(n, e3), _dot(n, d))
        for a, b in zip(xs[0::2], xs[1::2]):
            # (to 0.1 µm: two faces' crossings at one corner the very same
            # point, else the section never closes)
            pa = (round(_dot(_sub(a, a3), e3), 7),
                  round(_dot(_sub(a, a3), d), 7))
            pb = (round(_dot(_sub(b, a3), e3), 7),
                  round(_dot(_sub(b, a3), d), 7))
            if math.dist(pa, pb) > 1e-7:
                segs.append((pa, pb, n2, f["color"]))
    if not segs:
        return []
    # a body left OPEN by its maker (a mansard's underside steps at its
    # break with no face there): its section's loose ends one over the
    # other joined, so it closes — the join decides nothing (no normal)
    ends = Counter()
    for a, b, _n, _c in segs:
        ends[a] += 1
        ends[b] += 1
    loose: dict = {}
    for p, k in ends.items():
        if k == 1:
            loose.setdefault(round(p[0], 6), []).append(p)
    for ps in loose.values():
        if len(ps) >= 2 and len(ps) % 2 == 0:
            ps.sort(key=lambda p: p[1])
            for a, b in zip(ps[0::2], ps[1::2]):
                segs.append((a, b, (0.0, 0.0), None))
    lines = [LineString([a, b]) for a, b, _n, _c in segs]
    out = []
    for poly in polygonize(unary_union(lines)):
        if poly.area < 1e-8:
            continue
        rp = poly.representative_point()
        got = _inside(rp, segs)
        if got is not None:
            out.append((poly, got))
    return out


def _inside(rp, segs):
    """The colour of the body point ``rp`` lies in — None: a hollow.
    The nearest section line along ±h (then ±s) decides: its face looking
    away from the point, the point is inside."""
    x0, y0 = rp.x, rp.y
    for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        hits = []
        for (ax, ay), (bx, by), n2, col in segs:
            # the ray (x0, y0) + t (dx, dy) against the segment
            ex, ey = bx - ax, by - ay
            den = dx * ey - dy * ex
            if abs(den) < 1e-12:
                continue
            t = ((ax - x0) * ey - (ay - y0) * ex) / den
            u = ((ax - x0) * dy - (ay - y0) * dx) / den
            if t > 1e-9 and -1e-9 <= u <= 1 + 1e-9:
                hits.append((t, n2[0] * dx + n2[1] * dy, col))
        if not hits:
            continue
        t0 = min(h[0] for h in hits)
        near = [h for h in hits if h[0] < t0 + 1e-7]
        # two bodies touching there (a rafter's top under the layer over
        # it): the one whose face looks away along the ray holds the point
        out = [h for h in near if h[1] > 1e-6]
        if out:
            return out[0][2]
        # looking in, or along: ask another way — a body may be OPEN where
        # another closes it (a rafter: its sides only, the layers its top
        # and bottom), so a hollow is one no way finds inside
    return None


def _caps(faces, hole, fr, band, keepk, rafter):
    """(the faces closing the opening's sides, the trimmers across the
    rafters it cut)."""
    from shapely.geometry import box
    from shapely.geometry.polygon import orient
    o, u, v, d = fr
    ring = list(orient(hole, 1.0).exterior.coords)[:-1]
    lo, hi = (band if band is not None else (-1e5, 1e5))
    caps, heads = [], []
    rk = _key(rafter) if rafter is not None else None
    for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        L = math.dist(a, b)
        if L < 1e-6:
            continue
        a3 = _xyz(fr, a[0], a[1], 0.0)
        e3 = _unit(_sub(_xyz(fr, b[0], b[1], 0.0), a3))
        into = _cross(d, e3)                  # toward the opening's inside
        sec = _section(faces, a3, e3, d, keepk)
        clip = box(0.0, lo, L, hi)

        def P(s, h, off=0.0):
            return tuple(a3[j] + s * e3[j] + h * d[j] - off * into[j]
                         for j in range(3))
        cut_rafters = []
        for poly, col in sec:
            for g in _polys(poly.intersection(clip)):
                if g.area < 1e-8:
                    continue
                ext = [P(s, h) for s, h in list(g.exterior.coords)[:-1]]
                hs = [[P(s, h) for s, h in list(r.coords)[:-1]]
                      for r in g.interiors]
                caps.append(_face(col, into, ext, hs))
                if rk is not None and _key(col) == rk:
                    cut_rafters.append(g)
        if not cut_rafters:
            continue
        # a TRIMMER: across the rafters this side cut — when they cross it
        # (not one cut along its length), from the whole rafter on its
        # left to the one on its right, as deep as they are
        widths = [g.bounds[2] - g.bounds[0] for g in cut_rafters]
        if max(widths) > min(0.30, 0.5 * L):
            continue
        h0 = min(g.bounds[1] for g in cut_rafters)
        h1 = max(g.bounds[3] for g in cut_rafters)
        whole = [poly for poly, col in sec if _key(col) == rk
                 and poly.bounds[3] > h0 + 1e-4 and poly.bounds[1] < h1 - 1e-4]
        left = max((p.bounds[2] for p in whole if p.bounds[2] < 1e-6),
                   default=0.0)
        right = min((p.bounds[0] for p in whole if p.bounds[0] > L - 1e-6),
                    default=L)
        tw = max(widths)
        heads += box_faces(lambda s, h, c: P(s, h, c),
                           left + EPS, right - EPS, h0 + EPS, h1 - EPS,
                           EPS, EPS + tw, rafter)
    return caps, heads


def box_faces(F, s0, s1, h0, h1, c0, c1, color) -> list:
    """A box F(s, h, c) over [s0, s1] × [h0, h1] × [c0, c1], outward (F
    any right- or left-handed map: each face turned out from its middle)."""
    if s1 - s0 < 1e-6 or h1 - h0 < 1e-6 or c1 - c0 < 1e-6:
        return []
    mid = F((s0 + s1) / 2, (h0 + h1) / 2, (c0 + c1) / 2)
    quads = (((s0, h0, c0), (s1, h0, c0), (s1, h1, c0), (s0, h1, c0)),
             ((s0, h0, c1), (s1, h0, c1), (s1, h1, c1), (s0, h1, c1)),
             ((s0, h0, c0), (s1, h0, c0), (s1, h0, c1), (s0, h0, c1)),
             ((s0, h1, c0), (s1, h1, c0), (s1, h1, c1), (s0, h1, c1)),
             ((s0, h0, c0), (s0, h1, c0), (s0, h1, c1), (s0, h0, c1)),
             ((s1, h0, c0), (s1, h1, c0), (s1, h1, c1), (s1, h0, c1)))
    out = []
    for q in quads:
        loop = [F(*p) for p in q]
        c = tuple(sum(p[j] for p in loop) / 4 for j in range(3))
        out.append(_face(color, _sub(c, mid), loop, []))
    return out


def prism(F, poly, h0, h1, color) -> list:
    """A shapely polygon (with holes) of a frame's (u, v) made thick from
    h0 to h1 along its d; F(a, b, h) → world. Outward."""
    from shapely.geometry.polygon import orient
    out = []
    for g in _polys(poly):
        g = orient(g, 1.0)
        rings = [list(g.exterior.coords)[:-1]] + \
            [list(r.coords)[:-1] for r in g.interiors]
        up = _sub(F(0, 0, 1), F(0, 0, 0))
        top = [F(a, b, h1) for a, b in rings[0]]
        out.append(_face(color, up, top,
                         [[F(a, b, h1) for a, b in r] for r in rings[1:]]))
        out.append(_face(color, tuple(-x for x in up),
                         [F(a, b, h0) for a, b in rings[0]],
                         [[F(a, b, h0) for a, b in r] for r in rings[1:]]))
        for r in rings:
            for p, q in zip(r, r[1:] + r[:1]):
                loop = [F(p[0], p[1], h0), F(q[0], q[1], h0),
                        F(q[0], q[1], h1), F(p[0], p[1], h1)]
                # out: away from the solid — the outer ring's sides away
                # from its middle, a hole's into the hole (CCW / CW turn)
                e = _sub(F(q[0], q[1], 0), F(p[0], p[1], 0))
                side = _cross(e, up)
                out.append(_face(color, side, loop, []))
    return out


def draped(F, poly, z_of, h0, h1, color) -> list:
    """As ``prism``, its bottom and top following ``z_of(a, b)`` (+ h0, +
    h1) — a curb on a slope."""
    def G(a, b, h):
        return F(a, b, z_of(a, b) + h)
    return prism(G, poly, h0, h1, color)


# ── the roof's openings, its windows ─────────────────────────────────────

def _rafter_color():
    from . import structure as S
    return S.RAFTER_COLOR


def _trussed(r):
    from . import structure as S
    return S._trussed(r)


def _hole_polys(r):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    ps = []
    for h in r.get("holes") or []:
        try:
            p = Polygon(h)
            ps.append(p if p.is_valid else p.buffer(0))
        except Exception:  # noqa: BLE001
            continue
    u = unary_union(ps) if ps else None
    return [Polygon(g.exterior) for g in _polys(u)]


def plane_at(planes, x, y):
    """The slope over plan point (x, y) — the highest; None: none."""
    from shapely.geometry import Point
    p = Point(x, y)
    best = None
    for pl in planes:
        if pl.poly.buffer(1e-6).contains(p) and (
                best is None or pl.z(x, y) > best.z(x, y)):
            best = pl
    return best


def window_frame(pl):
    """The frame (O, e1, e2, n) of a slope: (u, v) its own (s, z) —
    ``Plane.local`` —, d square to it, outward; h from its underside."""
    e1, e2, n = pl.axes()
    ox, oy = pl.origin
    return ((ox, oy, pl.z(ox, oy)), e1, e2, n)


def window_rect(pl, w):
    from shapely.geometry import box
    s, c = pl.local(w["x"], w["y"])
    return box(s - w["w"] / 2, c - w["l"] / 2, s + w["w"] / 2, c + w["l"] / 2)


def thick(pl) -> float:
    """A slope's thickness square to it."""
    return pl.dz * math.cos(math.radians(pl.angle))


def fit_window(planes, w: dict) -> tuple:
    """(the window moved inside its slope — ``EDGE`` off its edges, as
    near where asked as it goes —, None) or (None, why)."""
    from shapely.affinity import translate
    from shapely.geometry import Point
    from shapely.ops import nearest_points
    pl = plane_at(planes, w["x"], w["y"])
    if pl is None:
        return None, "Click on a slope of a roof"
    room = pl.local_poly().buffer(-EDGE, join_style=2)
    hw, hl = w["w"] / 2, w["l"] / 2
    ok = room
    for dx, dy in ((hw, hl), (-hw, hl), (hw, -hl), (-hw, -hl)):
        ok = ok.intersection(translate(room, -dx, -dy))
    if ok.is_empty or ok.area < 1e-8:
        return None, "Too big for that slope"
    s, c = pl.local(w["x"], w["y"])
    p = Point(s, c)
    if not ok.buffer(1e-9).contains(p):
        p = nearest_points(ok, p)[0]
    o3, e1, e2, _n = window_frame(pl)
    x = o3[0] + p.x * e1[0] + p.y * e2[0]
    y = o3[1] + p.x * e1[1] + p.y * e2[1]
    return dict(w, x=round(x, 4), y=round(y, 4)), None


def why_hole(r: dict, faces, hole_pts) -> str | None:
    """Why an opening drawn at ``hole_pts`` cannot go in roof ``r`` (built
    as ``faces``) — None: it can."""
    from shapely.geometry import Polygon
    if r.get("kind") == "tower":        # (rooftower: nothing cut in it)
        from .rooftower import WHY as _TOWER_WHY
        return _TOWER_WHY
    if r.get("cover") == "glass":
        return GLASS_WHY
    try:
        hole = Polygon(hole_pts)
        hole = hole if hole.is_valid else hole.buffer(0)
    except Exception:  # noqa: BLE001
        return "Too small for an opening"
    if hole.area < 0.01:
        return "Too small for an opening"
    if _trussed(r) and _hits(faces, hole, PLAN, None, _rafter_color()):
        return TRUSS_WHY
    return None


def why_window(r: dict, faces, planes, w: dict) -> str | None:
    if r.get("kind") == "tower":        # (rooftower: nothing cut in it)
        from .rooftower import WHY as _TOWER_WHY
        return _TOWER_WHY
    if r.get("cover") == "glass":
        return GLASS_WHY
    pl = plane_at(planes, w["x"], w["y"])
    if pl is None:
        return "Click on a slope of a roof"
    if r.get("chim") or r.get("dorm"):
        # on a chimney or a dormer (R5): refused, as they refuse it
        from shapely.geometry import Polygon
        from . import roofdormer as DM
        o3, e1, e2, _n = window_frame(pl)
        plan = Polygon([(o3[0] + a * e1[0] + b * e2[0],
                         o3[1] + a * e1[1] + b * e2[1]) for a, b in
                        list(window_rect(pl, w).exterior.coords)[:-1]])
        others = [g for g in DM.footprints(dict(r, rwin=[]), planes)]
        if any(g.intersects(plan.buffer(0.05)) for g in others):
            return DM.WHY_NEAR
    if _trussed(r) and _hits(faces, window_rect(pl, w), window_frame(pl),
                             _band(pl), _rafter_color()):
        return TRUSS_WHY
    return None


def _band(pl):
    return (BAND[0], thick(pl) + BAND[1])


def _hits(faces, hole, fr, band, color) -> bool:
    """Any face of ``color`` the prism of ``hole`` would cut."""
    k = _key(color)
    for f in faces:
        if _key(f.get("color")) != k:
            continue
        if _cut_face(f, hole, hole.bounds, fr, band) != [f]:
            return True
    return False


def _one_cut(faces, hole, fr, band, keep):
    keepk = {_key(c) for c in keep}
    rafter = None if keep else _rafter_color()
    caps, heads = _caps(faces, hole, fr, band, keepk, rafter)
    return cut(faces, hole, fr, band, keep) + caps + heads


def apply(r: dict, faces: list, base: float, wall_t: float) -> list:
    """The roof's faces with its openings and roof windows cut, closed and
    filled — ``faces`` as they were when it has none."""
    if not has_cuts(r) or r.get("cover") == "glass":
        return faces
    from . import roofplanes as RP
    keep = (_rafter_color(),) if _trussed(r) else ()
    planes = RP.roof_planes(r, base, wall_t)
    out = list(faces)
    extra = []
    for hole in _hole_polys(r):
        out = _one_cut(out, hole, PLAN, None, keep)
        extra += _fill(r, hole, planes)
    for w in r.get("rwin") or []:
        pl = plane_at(planes, w["x"], w["y"])
        if pl is None:
            continue                     # (off the roof now: nothing cut)
        fr = window_frame(pl)
        rect = window_rect(pl, w)
        out = _one_cut(out, rect, fr, _band(pl), keep)
        extra += window_faces(pl, w)
    if r.get("chim"):
        # its CHIMNEYS (R5 lot 2 — roofchim.py): straight down through it
        # as an opening, 1 mm round each; their foot on the level's floor
        # (``_z0``, given by structure) or just under the roof
        from . import roofchim as CH
        for c in r["chim"]:
            out = _one_cut(out, CH.hole(c), PLAN, None, keep)
            extra += CH.faces(c, planes, base, r.get("_z0"))
    if r.get("dorm"):
        # its DORMERS (R5 lot 3 — roofdormer.py): the roof opened inside
        # their walls (1 mm round), back to where their cheeks end
        from . import roofdormer as DM
        color = DM.cover_color(r)
        for d in r["dorm"]:
            fr = DM.frame(d, planes)
            if fr is None or not DM.ok(fr):
                continue                 # (off its slope now: nothing cut)
            out = _one_cut(out, DM.hole(fr), PLAN, None, keep)
            extra += DM.faces(d, planes, color)
    if r.get("sol"):
        # its SOLAR PANELS (R7 lot 1 — roofsolar.py): on its slopes, off
        # their edges and round what stands on them — nothing cut
        from . import roofsolar as SO
        extra += SO.faces(r, planes)
    return out + extra


def _top_of(planes):
    from . import roofplanes as RP

    def z(x, y):
        got = RP.roof_z_at(planes, x, y, top=True)
        if got is None:                  # off the roof's slopes: the
            got = max((p.z(x, y) + p.dz for p in planes), default=0.0)
        return got
    return z


def _fill(r, hole, planes) -> list:
    """An opening's curb and what fills it (its frame and glass)."""
    fill = r.get("hfill", DEFAULTS["hfill"])
    hc = float(r.get("hcurb", DEFAULTS["hcurb"]))
    if not planes:
        return []
    z = _top_of(planes)

    def F(a, b, h):
        return (a, b, h)
    out = []
    if hc > 1e-6:
        # its curb: round the opening, from 2 cm in the roof up to hc
        from . import structure as S
        ring = hole.buffer(CURB_T, join_style=2).difference(hole)
        out += draped(F, ring, z, -0.02, hc, S.GABLE_COLOR)
    if fill == "open":
        return out
    fc = CW.FRAMES.get(r.get("hfc"), CW.FRAMES[DEFAULTS["hfc"]])
    gc = CW.GLASSES.get(r.get("hgc"), CW.GLASSES[DEFAULTS["hgc"]])
    outer = hole.buffer(CURB_T if hc > 1e-6 else FLASH, join_style=2)
    inner = hole.buffer(-FRAME_W, join_style=2)
    if inner.is_empty or inner.area < 1e-4:
        inner = hole.buffer(-0.01, join_style=2)
    out += draped(F, outer.difference(inner), z, hc + EPS, hc + FRAME_H, fc)
    top = hc + FRAME_H
    if fill == "flat":
        out += draped(F, hole.buffer(-FRAME_W / 2, join_style=2), z,
                      top - 0.02 - GLASS_T, top - 0.02, gc)
        return out
    out += _dome(hole.buffer(-FRAME_W / 2, join_style=2), z, top + EPS,
                 fill == "pyramid", gc)
    return out


def _dome(base, z, h0, pyramid, color) -> list:
    """A dome (or a pyramid) of glass on ``base`` (plan), its foot at
    z(x, y) + h0 — a shell 6 mm thick, closed at its foot."""
    from shapely.geometry.polygon import orient
    g = _polys(base)
    if not g:
        return []
    g = orient(max(g, key=lambda p: p.area), 1.0)
    ring = list(g.exterior.coords)[:-1]
    c = g.centroid
    cx, cy = c.x, c.y
    H = min(max(0.25 * math.sqrt(g.area), 0.10), 0.80)
    n = 1 if pyramid else 6
    T = 0.006

    def row(k, shrink, rise):
        th = (math.pi / 2) * k / n
        sc = (1.0 - k / n) if pyramid else math.cos(th)
        up = (k / n) if pyramid else math.sin(th)
        out = []
        for x, y in ring:
            dx, dy = x - cx, y - cy
            m = math.hypot(dx, dy) or 1.0
            kk = max(m - shrink, 0.0) / m * sc
            px, py = cx + dx * kk, cy + dy * kk
            out.append((px, py, z(px, py) + h0 + rise * up))
        return out
    outer = [row(k, 0.0, H) for k in range(n + 1)]
    inner = [row(k, T, H - T) for k in range(n + 1)]
    ctr = (cx, cy, z(cx, cy) + h0 - H)
    m = len(ring)
    faces = []
    for rows, sgn in ((outer, 1.0), (inner, -1.0)):
        for k in range(n):
            lo, hi = rows[k], rows[k + 1]
            for i in range(m):
                j = (i + 1) % m
                for t in ((lo[i], lo[j], hi[j]), (lo[i], hi[j], hi[i])):
                    if min(math.dist(t[0], t[1]), math.dist(t[1], t[2]),
                           math.dist(t[0], t[2])) < 1e-7:
                        continue
                    mc = tuple(sum(p[q] for p in t) / 3 for q in range(3))
                    want = tuple(sgn * v for v in _sub(mc, ctr))
                    faces.append(_face(color, want, list(t), []))
    # its foot: the strip between the two shells, looking down
    for i in range(m):
        j = (i + 1) % m
        faces.append(_face(color, (0.0, 0.0, -1.0),
                           [outer[0][i], outer[0][j], inner[0][j],
                            inner[0][i]], []))
    return faces


def window_faces(pl, w) -> list:
    """A roof window in its slope: its frame round the opening, from under
    the roof's top to ``WIN_UP`` over it, its glass near the frame's top,
    and the flashing round it lying on the roof."""
    fr = window_frame(pl)

    def F(a, b, h):
        return _xyz(fr, a, b, h)
    t = thick(pl)
    rect = window_rect(pl, w)
    fc = CW.FRAMES.get(w.get("fc"), CW.FRAMES[WIN_DEFAULTS["fc"]])
    gc = CW.GLASSES.get(w.get("gc"), CW.GLASSES[WIN_DEFAULTS["gc"]])
    outer = rect.buffer(-EPS, join_style=2)
    inner = rect.buffer(-FRAME_W, join_style=2)
    out = prism(F, outer.difference(inner), max(t - 0.12, EPS),
                t + WIN_UP, fc)
    out += prism(F, inner.buffer(FRAME_W / 2, join_style=2),
                 t + WIN_UP - 0.025 - GLASS_T, t + WIN_UP - 0.025, gc)
    out += prism(F, rect.buffer(FLASH, join_style=2).difference(
        rect.buffer(EPS, join_style=2)), t + EPS, t + 0.03, fc)
    return out


def count(r: dict) -> dict:
    """{"holes": n, "hole_m2": plan m², "windows": {"W × L": n}}."""
    hs = _hole_polys(r)
    wins: dict = {}
    for w in r.get("rwin") or []:
        k = f"{round(w['w'] * 100)} × {round(w['l'] * 100)}"
        wins[k] = wins.get(k, 0) + 1
    chims: dict = {}
    from . import roofchim as CH
    for c in r.get("chim") or []:
        k = ("metal" if c.get("k") == "metal" else "masonry", CH.label(c))
        chims[k] = chims.get(k, 0) + 1
    dorms: dict = {}
    for d in r.get("dorm") or []:
        k = (d.get("k", "gable"), round(float(d["w"]) * 100))
        dorms[k] = dorms.get(k, 0) + 1
    return {"holes": len(hs), "hole_m2": sum(h.area for h in hs),
            "windows": wins, "chimneys": chims, "dormers": dorms}
