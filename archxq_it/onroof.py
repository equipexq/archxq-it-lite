# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""STANDING ON A ROOF — R5 of PLANO_TELHADOS_2.md, lot 1 (07/12/2026, his
go: «pode seguir para R5»).

A low wall, a railing, a column standing on a PITCHED roof: its foot
follows the slope — cut along the roof's top, 1 mm over it (nothing
coplanar), the cut closed by a sloped face, split where the roof bends
(a ridge, a hip, a valley). The element is built as ever, from low enough
(the lowest point of the roof under it), and ``footed`` takes away what
lies under the roof: the mirror of ``walls.topped``, which cuts a wall
under its own top.

The roof's top comes from ``roofplanes`` (R0): each slope a REGION — its
plan and its top's plane z = a·x + b·y + c. Where two regions overlap
(a roof on another) the higher wins, as ``roof_z_at`` reads it.

What it assumes, as every element it serves is: where it crosses the
roof, the element is UPRIGHT-sided (a wall, a post, a plinth) — the cut
is closed with its plan there. Pure geometry (no Qt): the Lite builds a
Pro file's elements with it."""
from __future__ import annotations

import math

#: the foot this far over the roof's top (nothing coplanar — the rule)
GAP = 0.001


class Region:
    """One slope's top: its plan (shapely) and its plane z = a·x + b·y + c."""
    __slots__ = ("poly", "abc", "angle", "_fat")

    def __init__(self, poly, abc):
        self.poly = poly
        self.abc = abc
        self.angle = math.degrees(math.atan(math.hypot(abc[0], abc[1])))
        self._fat = None

    def has(self, x: float, y: float) -> bool:
        """(x, y) on this region, its edge included — its plan grown by a
        hair once, prepared: asked for every corner of every face (a
        point and a buffer each time cost a low wall's drag 1 s)."""
        if self._fat is None:
            import shapely
            self._fat = self.poly.buffer(1e-6)
            shapely.prepare(self._fat)
        import shapely
        return bool(shapely.contains_xy(self._fat, x, y))

    def z(self, x: float, y: float) -> float:
        a, b, c = self.abc
        return a * x + b * y + c


def regions_of(planes) -> list:
    """[Region] from ``roofplanes.Plane``s (one roof's or several): each
    slope's TOP, the regions made not to overlap — where two do, the
    higher keeps the overlap."""
    from shapely.ops import unary_union
    raw = []
    for pl in planes:
        a, b, c = pl.abc
        raw.append((pl.poly, (a, b, c + pl.dz)))
    if not raw:
        return []

    def mid(item):
        poly, abc = item
        p = poly.representative_point()
        return abc[0] * p.x + abc[1] * p.y + abc[2]
    raw.sort(key=mid, reverse=True)
    # each slope cut by the HIGHER ones that reach it (their boxes meet
    # its box) — not by the union of all the higher ones, which grew to
    # 15 000 corners on a level of 40 roofs (3 017 slopes: 3.5 s → 0.6 s,
    # tempo real 11/12/2026; the building built from it: the same, byte
    # for byte — tests/test_roof_memo)
    from shapely import STRtree
    tree = STRtree([p for p, _abc in raw])
    out = []
    for i, (poly, abc) in enumerate(raw):
        hits = sorted(int(j) for j in tree.query(poly) if j < i)
        got = poly.difference(unary_union([raw[j][0] for j in hits])) \
            if hits else poly
        for g in _polys(got):
            if g.area > 1e-6:
                out.append(Region(g, abc))
    return out


def level_regions(doc: dict, lid, z0: float, under: float,
                  walls=None) -> list:
    """The regions of the roofs of level ``lid`` (its floor at ``z0``, its
    walls' tops at ``under``) — what a thing «standing on the roof» of
    that level stands on. Canopies are not roofs to stand on."""
    from . import roofplanes as RP
    from . import structure as S
    if walls is None:
        walls = [w for w in doc.get("walls") or [] if w.get("level") == lid]
    wall_t = max((float(w["t"]) for w in walls), default=0.20)
    roofs = [r for r in doc.get("structure") or []
             if r.get("type") == "roof" and r.get("level") == lid
             and r.get("kind") != "canopy" and S.why_not(r) is None]
    # read once per state of its roofs: a low wall / column dragged on
    # them asks every frame (its roofs' solids took ~0.35 s each time)
    import json
    try:
        key = json.dumps([lid, round(z0, 6), round(under, 6), wall_t, roofs],
                         sort_keys=True, default=str)
    except (TypeError, ValueError):
        key = None
    if key is not None and key in _CACHE:
        return list(_CACHE[key])
    planes = []
    for r in roofs:
        try:
            base = S.roof_base(r, {"z0": z0, "under": under})
            planes += RP.roof_planes(r, base, wall_t)
        except Exception:  # noqa: BLE001 — a roof less to stand on
            continue
    out = regions_of(planes)
    if key is not None:
        if len(_CACHE) >= 32:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = out
    return list(out)


#: level_regions' answers by its roofs' state (the oldest out first)
_CACHE: dict = {}


def z_at(regs, x: float, y: float) -> float | None:
    """The roof's top at (x, y); None: not over it."""
    for r in regs:
        if r.has(x, y):
            return r.z(x, y)
    return None


def under(regs, shape) -> list:
    """The regions under a plan shape (shapely)."""
    return [r for r in regs if r.poly.intersects(shape)
            and r.poly.intersection(shape).area > 1e-9]


def span(regs, shape) -> tuple | None:
    """(lowest, highest) of the roof's top under a plan shape — its corners
    and every roof corner inside it (planes: the extremes are at corners);
    None: no roof under it."""
    got = []
    for r in under(regs, shape):
        part = r.poly.intersection(shape)
        for g in _polys(part):
            for x, y in list(g.exterior.coords)[:-1]:
                got.append(r.z(x, y))
    if not got:
        return None
    return min(got), max(got)


def bent(regs, line) -> list:
    """The plan line with a point where it crosses a region's edge (a
    ridge, a hip, a valley, the eaves): what follows the roof bends there,
    exactly — never a chord across the ridge."""
    from shapely.geometry import LineString, Point
    out = [tuple(line[0])]
    for a, b in zip(line, line[1:]):
        seg = LineString([a, b])
        L = seg.length
        ts = []
        for r in regs:
            hit = seg.intersection(r.poly.exterior)
            for g in getattr(hit, "geoms", [hit]):
                if g.is_empty:
                    continue
                pts = [g] if g.geom_type == "Point" else \
                    [Point(c) for c in g.coords]
                for p in pts:
                    t = seg.project(p)
                    if 1e-4 < t < L - 1e-4:
                        ts.append(t)
        for t in sorted(set(round(t, 7) for t in ts)):
            p = seg.interpolate(t)
            if math.dist(out[-1], (p.x, p.y)) > 1e-4:
                out.append((p.x, p.y))
        if math.dist(out[-1], tuple(b)) > 1e-9:
            out.append(tuple(b))
    return out


def pitched(regs, shape, tol: float = 0.05) -> bool:
    """Some slope under the shape is pitched (more than ``tol`` degrees)."""
    return any(r.angle > tol for r in under(regs, shape))


# ---- the cut -----------------------------------------------------------------------
def _polys(g) -> list:
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g] if g.area > 1e-12 else []
    return [p for x in getattr(g, "geoms", []) for p in _polys(x)]


def _plane_of(loop):
    nx = ny = nz = 0.0
    k = len(loop)
    for i in range(k):
        a, b = loop[i], loop[(i + 1) % k]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    m = math.sqrt(nx * nx + ny * ny + nz * nz)
    if m < 1e-12:
        return None
    n = (nx / m, ny / m, nz / m)
    return n, sum(n[i] * loop[0][i] for i in range(3))


def _half(poly, g):
    from .walls import _half as H
    return H(poly, g)


class _Face2D:
    """A planar face seen in its own 2D: the axis it faces most dropped."""

    def __init__(self, n, d):
        self.n, self.d = n, d
        self.ax = max(range(3), key=lambda i: abs(n[i]))
        self.keep = [i for i in range(3) if i != self.ax]
        #: upright: its plan is a line, read along the kept horizontal axis
        self.upright = abs(n[2]) < 1e-9

    def to2(self, p):
        return (p[self.keep[0]], p[self.keep[1]])

    def to3(self, q):
        n, d, ax, keep = self.n, self.d, self.ax, self.keep
        p = [0.0, 0.0, 0.0]
        p[keep[0]], p[keep[1]] = q
        p[ax] = (d - n[keep[0]] * q[0] - n[keep[1]] * q[1]) / n[ax]
        return tuple(p)

    def region(self, reg, box):
        """The region's prism (upright, over its plan) in this 2D, within
        ``box`` (minx, miny, maxx, maxy)."""
        from shapely.geometry import LineString, box as B
        from shapely.ops import transform, unary_union
        if self.ax == 2:                 # the 2D is the plan itself
            return reg.poly
        if not self.upright:
            # (y, z) or (x, z) → plan: the other horizontal from the plane
            n, d, ax, keep = self.n, self.d, self.ax, self.keep

            def back(x, y, z=None):
                xs = x if hasattr(x, "__len__") else [x]
                ys = y if hasattr(y, "__len__") else [y]
                h, v = [], []
                for px, py in zip(xs, ys):
                    p = [px, py, 0.0]
                    # z on the face at this plan point
                    zz = (d - n[0] * px - n[1] * py) / n[2]
                    p[2] = zz
                    h.append(p[keep[0]])
                    v.append(p[keep[1]])
                if hasattr(x, "__len__"):
                    return tuple(h), tuple(v)
                return h[0], v[0]
            try:
                return transform(back, reg.poly).buffer(0)
            except Exception:  # noqa: BLE001
                return None
        # upright: the plan point hangs on the kept horizontal only
        k0 = self.keep[0]                # 0 or 1 (x or y): horizontal
        x0, y0, x1, y1 = box
        pad = 1.0

        def plan(t):
            p = self.to3((t, 0.0))
            return (p[0], p[1])
        a, b = x0 - pad, x1 + pad
        line = LineString([plan(a), plan(b)])
        hit = line.intersection(reg.poly)
        strips = []
        L = max(math.dist(plan(a), plan(b)), 1e-12)
        for g in getattr(hit, "geoms", [hit]):
            if g.is_empty or g.geom_type not in ("LineString",
                                                 "LinearRing"):
                continue
            ts = [a + (b - a) * math.dist(plan(a), c) / L for c in g.coords]
            lo, hi = min(ts), max(ts)
            if hi - lo > 1e-9:
                strips.append(B(lo, y0 - pad, hi, y1 + pad))
        del k0
        return unary_union(strips) if strips else None


def _rec(f):
    return f if isinstance(f, dict) else {"loop": f, "holes": []}


def footed(faces: list, regs: list, lift: float = GAP) -> list:
    """The faces less what lies under the roof's top + ``lift``: each face
    split by the regions under it and clipped by its region's plane (keep
    over it), put back together in its own plane — one face, its edge bent
    where the roof bends. Faces looking DOWN that it takes away are the
    element's foot: the plan they had, per region, comes back as the cut's
    lid, lying on the roof (its colour and keys theirs). Faces over no
    region stay exactly as they were."""
    if not faces or not regs:
        return faces
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    out = []
    feet: dict = {}                       # region index → [(plan poly, rec)]
    boxes = [(r.poly.bounds, r) for r in regs]
    for f in faces:
        rec = _rec(f)
        loop = rec["loop"]
        holes = rec.get("holes") or []
        if len(loop) < 3:
            out.append(f)
            continue
        xs = [p[0] for p in loop]
        ys = [p[1] for p in loop]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        # wholly over every slope near its box (each plane's highest is on
        # a corner of the box): as it is — a railing's bars, its rail (a
        # ring on a hip: most of its faces, two slopes under them). Read
        # off the regions' boxes first: no shapely for them (fast drags)
        near = [r for (bx0, by0, bx1, by1), r in boxes
                if bx0 <= x1 + 1e-6 and x0 - 1e-6 <= bx1
                and by0 <= y1 + 1e-6 and y0 - 1e-6 <= by1]
        if not near:
            out.append(f)
            continue
        zlo = min(p[2] for p in loop)
        if all(zlo >= max(r.abc[0] * x + r.abc[1] * y + r.abc[2]
                          for x in (x0, x1) for y in (y0, y1)) + lift - 1e-9
               for r in near):
            out.append(f)
            continue
        from shapely.geometry import box as B
        fb = B(x0 - 1e-6, y0 - 1e-6, x1 + 1e-6, y1 + 1e-6)
        mine = [(i, r) for i, r in enumerate(regs) if r.poly.intersects(fb)]
        if not mine:
            out.append(f)
            continue
        # wholly over the roof here (every corner over its region's top +
        # lift, the roof a plane under each corner's region): as it is
        if all(_over(regs, mine, p, lift) for ring in [loop] + list(holes)
               for p in ring) and _no_bend(mine, fb):
            out.append(f)
            continue
        pl = _plane_of(loop)
        if pl is None:
            continue
        F = _Face2D(*pl)
        try:
            poly = Polygon([F.to2(p) for p in loop],
                           [[F.to2(p) for p in h] for h in holes]).buffer(0)
        except Exception:  # noqa: BLE001 — a face we cannot read: kept
            out.append(f)
            continue
        if poly.is_empty:
            continue
        sign = 1.0 if Polygon([F.to2(p) for p in loop]).exterior.is_ccw \
            else -1.0
        down = pl[0][2] < -0.3
        keep, covered = [], []
        for i, r in mine:
            rq = F.region(r, poly.bounds)
            if rq is None or rq.is_empty:
                continue
            part = poly.intersection(rq)
            covered.append(rq)
            if part.is_empty or part.area < 1e-12:
                continue
            a, b, c = r.abc

            def g(q, a=a, b=b, c=c):
                p = F.to3(q)
                return p[2] - (a * p[0] + b * p[1] + c) - lift
            keep += _polys(_half(part, g))
            if down:
                gone = _half(part, lambda q, g=g: -g(q))
                for gp in _polys(gone):
                    if F.ax == 2:
                        pp = gp
                    else:
                        pp = Polygon([F.to3(q)[:2] for q in
                                      list(gp.exterior.coords)[:-1]]).buffer(0)
                    if pp.area > 1e-12:
                        # (by colour too: a pier standing in a wall keeps
                        # its own lid — one solid each)
                        feet.setdefault((i, _ck(rec)), []).append((pp, rec))
        rest = poly.difference(unary_union(covered)) if covered else poly
        keep += _polys(rest)
        if not keep:
            continue
        whole = unary_union(keep)
        if abs(whole.area - poly.area) < 1e-10 and \
                whole.symmetric_difference(poly).area < 1e-10:
            out.append(f)               # untouched after all
            continue
        own = [p for ring in [loop] + list(holes) for p in ring]
        mine_pts = {_k(p) for p in own}
        for part in _polys(whole):
            part = orient(part, sign)
            ext = _restore(_tidy([F.to3(q) for q in
                                  list(part.exterior.coords)[:-1]],
                                 mine_pts), own)
            if len(ext) < 3:
                continue
            out.append(dict(rec, loop=ext,
                            holes=[_restore(_tidy([F.to3(q) for q in
                                                   list(h.coords)[:-1]],
                                                  mine_pts), own)
                                   for h in part.interiors]))
    # the cut's lids: the foot's plan on each region's top, looking down —
    # with every point the cut sides have on its edges (never a T)
    if not feet:
        return out
    on_cut = {}
    for f in out:
        for ring in _rings(f):
            for p in ring:
                for i in {k[0] for k in feet}:
                    if abs(p[2] - regs[i].z(p[0], p[1]) - lift) < 1e-7:
                        on_cut.setdefault(i, set()).add(tuple(p))
    lids = []
    for (i, _c), items in feet.items():
        r = regs[i]
        u = unary_union([p.buffer(1e-9, join_style=2) for p, _ in items])
        u = u.buffer(-1e-9, join_style=2).intersection(r.poly)
        like = items[0][1]
        a, b, c = r.abc

        def up(q, a=a, b=b, c=c):
            return (q[0], q[1], a * q[0] + b * q[1] + c + lift)
        for part in _polys(u):
            if part.area < 1e-9:
                continue
            part = orient(part, -1.0)          # clockwise from above: down
            lids.append((i, dict(like,
                                 loop=[up(q) for q in list(
                                     part.exterior.coords)[:-1]],
                                 holes=[[up(q) for q in list(h.coords)[:-1]]
                                        for h in part.interiors])))
    # (two lids meeting at a ridge / a hip: each with the other's points
    # on their common edge — the regions' outlines may differ there)
    shared = {tuple(p) for _i, f in lids for ring in _rings(f) for p in ring}
    for i, f in lids:
        near = list(shared | on_cut.get(i, set()))
        out.append(dict(f, loop=_restore(f["loop"], near),
                        holes=[_restore(h, near) for h in f["holes"]]))
    return out


def _ck(rec):
    c = rec.get("color")
    return None if c is None else tuple(round(v, 3) for v in c[:3])


def _rings(f):
    if isinstance(f, dict):
        return [f["loop"]] + list(f.get("holes") or [])
    return [f]


def _k(p):
    return tuple(round(v, 6) for v in p)


def _tidy(ring, keep) -> list:
    """The ring without the points the pieces' union left in the middle of
    a straight edge (where two regions' strips met, over the cut) — never
    one of the face's own points (a neighbour may share it)."""
    pts = list(ring)
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a, p, b = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            if _k(p) in keep:
                continue
            u = [p[j] - a[j] for j in range(3)]
            v = [b[j] - p[j] for j in range(3)]
            cx = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
                  u[0] * v[1] - u[1] * v[0])
            lu = math.sqrt(sum(x * x for x in u))
            lv = math.sqrt(sum(x * x for x in v))
            if lu < 1e-9 or lv < 1e-9 or (
                    math.sqrt(sum(x * x for x in cx)) < 1e-9 * lu * lv
                    and sum(u[j] * v[j] for j in range(3)) > 0):
                del pts[i]
                changed = True
                break
    return pts


def _restore(ring, own) -> list:
    """The face's own points that lie on the ring's edges, put back (the
    union merges a straight run of edges into one — its neighbours still
    meet it at each of those points: never a T)."""
    if not own or len(ring) < 3:
        return ring
    out = []
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        out.append(a)
        d = [b[j] - a[j] for j in range(3)]
        L2 = sum(x * x for x in d)
        if L2 < 1e-14:
            continue
        on = []
        for p in own:
            w = [p[j] - a[j] for j in range(3)]
            t = sum(w[j] * d[j] for j in range(3)) / L2
            if not 1e-7 < t < 1 - 1e-7:
                continue
            e = [w[j] - t * d[j] for j in range(3)]
            if sum(x * x for x in e) < 1e-12:
                on.append((t, tuple(p)))
        last = None
        for t, p in sorted(on):
            if last is None or abs(t - last) > 1e-9:
                out.append(p)
                last = t
    return out


def _over(regs, mine, p, lift) -> bool:
    for _i, r in mine:
        if r.has(p[0], p[1]):
            return p[2] >= r.z(p[0], p[1]) + lift - 1e-9
    return True


def _no_bend(mine, fb) -> bool:
    """Only one region under the face's box: the corners tell it all (with
    two, a ridge under an edge may stand over both its ends)."""
    return len(mine) == 1
