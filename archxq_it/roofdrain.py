# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A ROOF'S GUTTERS AND DOWNPIPES (PLANO_TELHADOS_2 R6, 05/12/2026 — Badis
#107, his go: «pode seguir pela sua sugestão de ordem»).

A GUTTER — half-round or box, its width — hangs along every EAVE of the
roof (``roofplanes`` gives them: the level, lowest edges of the slopes on
the roof's outline), 1 mm off the fascia, its back 3 cm under the roof's
top edge, its corners mitred, its ends stopped, and falling 0.5 % to its
downpipes (or level). A DOWNPIPE leaves the gutter's floor, goes down
under the eaves, back to the wall (a swan neck) and down it, 3 cm off its
face, to the ground — or to a roof below — with a shoe at its foot.

Roofs without eaves drain the way they are made:
    hidden     its own gutter (built in): downpipes through the parapet;
    flat       behind a parapet: downpipes through the parapet;
    butterfly  its valley: a spout and a downpipe at the valley's ends.

The record (none of it: as before):
    "gtr"  gutter: "half" | "box" (none: no gutter)
    "gtw"  its width, m · "gtl" True: level (no fall)
    "dpa"  downpipes: "auto" (one every 10 m, at the corners) | "hand"
           ("dps": their plan points) | "none"; a roof with a gutter:
           "auto" when not said; one without eaves: "none"
    "dpd"  a downpipe's diameter, m
Pure geometry (the Lite builds a Pro file's gutters too): no Qt."""
from __future__ import annotations

import math

GUTTERS = ("half", "box")
DP_MODES = ("auto", "hand", "none")
KEYS = ("gtr", "gtw", "gtl", "dpa", "dps", "dpd")
DEFAULTS = {"gtr": "half", "gtw": 0.15, "gtl": False, "dpd": 0.08}
GTW_RANGE = (0.08, 0.40)
DPD_RANGE = (0.05, 0.20)
FALL = 0.005            # 0.5 % to the downpipes
EVERY = 10.0            # m of gutter for one downpipe (Auto)
SHEET = 0.015           # the gutter's sheet, as drawn
GAP = 0.001             # off the fascia (1 mm: never one plane)
UNDER = 0.03            # its back's top under the roof's top edge
OFF_WALL = 0.03         # a downpipe off the wall's face
CORNER = 0.10           # …and this far from a wall's corner at least
REACH = 3.5             # the wall looked for this far in, under the eaves
SEG = 12                # a downpipe's sides
SHOE = 0.10             # its shoe, out from the wall
MAX_HAND = 60


# ── the record ────────────────────────────────────────────────────────────

def _f(v, lo, hi, d):
    try:
        return min(max(float(v), lo), hi)
    except (TypeError, ValueError):
        return d


def clean(e: dict) -> dict:
    """The drainage keys of a roof record, checked — {}: none (as
    before)."""
    out = {}
    if e.get("gtr") in GUTTERS:
        out["gtr"] = e["gtr"]
    if e.get("dpa") in DP_MODES:
        out["dpa"] = e["dpa"]
    if not out:
        return {}
    out["gtw"] = _f(e.get("gtw"), *GTW_RANGE, DEFAULTS["gtw"])
    if e.get("gtl"):
        out["gtl"] = True
    out["dpd"] = _f(e.get("dpd"), *DPD_RANGE, DEFAULTS["dpd"])
    if out.get("dpa") == "hand":
        pts = []
        for p in e.get("dps") or []:
            try:
                pts.append([round(float(p[0]), 4), round(float(p[1]), 4)])
            except (TypeError, ValueError, IndexError):
                continue
        out["dps"] = pts[:MAX_HAND]
    return out


def drain_kind(r: dict) -> str:
    """"eave" (a gutter along its eaves), "hidden", "parapet" (a flat roof
    behind one) or "valley" (a butterfly)."""
    k = r.get("kind")
    if k == "hidden":
        return "hidden"
    if k == "butterfly":
        return "valley"
    if k == "flat" and float(r.get("parapet", 0.0)) > 1e-6:
        return "parapet"
    return "eave"


def gutter_of(r: dict) -> str | None:
    """"half" / "box" — None: no gutter of its own (none asked, or the
    roof drains another way)."""
    if drain_kind(r) != "eave":
        return None
    return r.get("gtr") if r.get("gtr") in GUTTERS else None


def dp_mode(r: dict) -> str:
    if r.get("dpa") in DP_MODES:
        return r["dpa"]
    return "auto" if gutter_of(r) else "none"


def active(r: dict) -> bool:
    """Something to build: a gutter, or downpipes."""
    if drain_kind(r) == "eave":
        return gutter_of(r) is not None
    return dp_mode(r) != "none"


def width(r: dict) -> float:
    return _f(r.get("gtw"), *GTW_RANGE, DEFAULTS["gtw"])


def diameter(r: dict) -> float:
    return _f(r.get("dpd"), *DPD_RANGE, DEFAULTS["dpd"])


# ── small vectors ─────────────────────────────────────────────────────────

def _sub(a, b):
    return tuple(a[i] - b[i] for i in range(len(a)))


def _add(a, b):
    return tuple(a[i] + b[i] for i in range(len(a)))


def _mul(a, k):
    return tuple(v * k for v in a)


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(len(a)))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(a):
    m = math.sqrt(_dot(a, a))
    return _mul(a, 1.0 / m) if m > 1e-12 else a


def _newell(loop):
    nx = ny = nz = 0.0
    k = len(loop)
    for i in range(k):
        a, b = loop[i], loop[(i + 1) % k]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return nx, ny, nz


def _face(loop, want, color) -> dict:
    if _dot(_newell(loop), want) < 0:
        loop = list(reversed(loop))
    return {"loop": loop, "holes": [], "color": color}


def _quad(q, want, color) -> list:
    """A quad facing ``want`` — two triangles when it is not flat (a
    gutter's fall round a mitred corner)."""
    n = _newell(q)
    m = math.sqrt(_dot(n, n))
    if m < 1e-14:
        return []
    n = _mul(n, 1.0 / m)
    if all(abs(_dot(n, _sub(p, q[0]))) < 1e-7 for p in q):
        return [_face(list(q), want, color)]
    return [_face([q[0], q[1], q[2]], want, color),
            _face([q[0], q[2], q[3]], want, color)]


# ── where the water goes: the runs ────────────────────────────────────────
# a RUN: {"kind": "eave" | "parapet" | "spout", "pts": [(x, y)], "closed",
#   "n": [outward unit per segment (a spout: one)], "ztop" / "zunder":
#   [per point], "pt" (a parapet's thickness), "zs" (a scupper's axis),
#   "lim": (lo, hi) along it a downpipe keeps to (None: the walls say)}

def _eave_runs(planes) -> list:
    from shapely.geometry import Point
    from shapely.ops import unary_union
    if not planes:
        return []
    outline = unary_union([p.poly.buffer(1e-6, join_style=2)
                           for p in planes]).buffer(-1e-6, join_style=2)
    bnd = outline.boundary
    segs = []
    for pl in planes:
        flat = pl.angle < 0.5
        ring = pl.poly.exterior
        pts = list(ring.coords)[:-1]
        if not ring.is_ccw:
            pts.reverse()
        lo = min(pl.z(x, y) for x, y in pts)
        k = len(pts)
        for i in range(k):
            a, b = pts[i], pts[(i + 1) % k]
            d = _sub(b, a)
            ln = math.hypot(*d)
            if ln < 1e-4:
                continue
            za, zb = pl.z(*a), pl.z(*b)
            if abs(za - zb) > 1e-4 or not flat and abs(za - lo) > 1e-3:
                continue
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if bnd.distance(Point(mid)) > 1e-4:
                continue
            n = (d[1] / ln, -d[0] / ln)
            if not flat and _dot(n, pl.up) > -0.5:
                continue                  # the slope rises away from it
            segs.append((a, b, n, za, za + pl.dz))
    if not segs:
        return []

    def key(p):
        return (round(p[0], 5), round(p[1], 5))
    starts = {}
    for s in segs:
        starts.setdefault(key(s[0]), []).append(s)
    ends = {key(s[1]) for s in segs}
    left = list(segs)
    runs = []
    while left:
        first = next((s for s in left if key(s[0]) not in ends), left[0])
        chain = [first]
        left.remove(first)
        while True:
            nxt = next((s for s in starts.get(key(chain[-1][1]), [])
                        if s in left), None)
            if nxt is None:
                break
            chain.append(nxt)
            left.remove(nxt)
        closed = key(chain[-1][1]) == key(chain[0][0]) and len(chain) > 1
        pts = [c[0] for c in chain] + ([] if closed else [chain[-1][1]])
        zt = [c[4] for c in chain] + ([] if closed else [chain[-1][4]])
        zu = [c[3] for c in chain] + ([] if closed else [chain[-1][3]])
        runs.append({"kind": "eave", "pts": pts, "closed": closed,
                     "n": [c[2] for c in chain], "ztop": zt, "zunder": zu,
                     "lim": None})
    return runs


def _frame(r):
    """(P(x, y) → plan, A, B, ux, uy) of a rectangle roof, as
    ``structure._roof_faces`` turns it (a hidden / butterfly one)."""
    from . import structure as S
    (cx, cy), u0, ha, v0, hb = S.rect_frame(r["corners"])
    along = ha >= hb
    ux, A, B = (u0, ha, hb) if along else (v0, hb, ha)
    if r.get("kind") in ("shed", "hidden") and r.get("fall") == "left":
        ux = (-ux[0], -ux[1])
    uy = (-ux[1], ux[0])

    def P(x, y):
        return (cx + ux[0] * x + uy[0] * y, cy + ux[1] * x + uy[1] * y)
    return P, A, B, ux, uy


def _hidden_runs(r, base) -> list:
    from . import structure as S
    if len(r.get("corners") or []) != 4:
        return []
    P, A, B, ux, uy = _frame(r)
    m = S.hidden_parts(r, A, B)
    pt = float(r.get("pt", 0.15))
    zs = base + m["g0"] + 0.02 + diameter(r) / 2 + 0.005
    out = []
    sides = [(P(-A, -B), P(A, -B), (-uy[0], -uy[1]))]
    if m["two"]:
        sides.append((P(A, B), P(-A, B), uy))
    for a, b, n in sides:
        c = pt + 0.02 + diameter(r) / 2
        out.append({"kind": "parapet", "pts": [a, b], "closed": False,
                    "n": [n], "ztop": [zs, zs], "zunder": [base, base],
                    "pt": pt, "zs": zs, "lim": (c, 2 * A - c)})
    return out


def _parapet_runs(r, base) -> list:
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    try:
        poly = Polygon(r["corners"])
        o = float(r.get("overhang", 0.0))
        if o > 1e-6:
            poly = poly.buffer(o, join_style=2)
        poly = orient(poly, 1.0)
    except Exception:  # noqa: BLE001
        return []
    pts = list(poly.exterior.coords)[:-1]
    t = float(r.get("t", 0.20))
    zs = base + t + 0.01 + diameter(r) / 2
    ns = []
    k = len(pts)
    for i in range(k):
        d = _sub(pts[(i + 1) % k], pts[i])
        ln = math.hypot(*d) or 1.0
        ns.append((d[1] / ln, -d[0] / ln))
    return [{"kind": "parapet", "pts": pts, "closed": True, "n": ns,
             "ztop": [zs] * k, "zunder": [base] * k,
             "pt": float(r.get("pt", 0.15)), "zs": zs, "lim": None}]


def _valley_runs(r, planes) -> list:
    from . import roofplanes as RP
    if len(r.get("corners") or []) != 4 or not planes:
        return []
    P, A, B, ux, uy = _frame(r)
    X = A + float(r.get("go", r.get("overhang", 0.0)))
    out = []
    for sx in (-1.0, 1.0):
        e = P(sx * X, 0.0)
        inn = P(sx * (X - 0.01), 0.0)
        zt = RP.roof_z_at(planes, *inn, top=True)
        zu = RP.roof_z_at(planes, *inn, top=False)
        if zt is None:
            continue
        rp = diameter(r) / 2
        n = (sx * ux[0], sx * ux[1])
        out.append({"kind": "spout", "pts": [e], "closed": False, "n": [n],
                    "ztop": [zt], "zunder": [zu], "pt": 0.10,
                    "zs": zt - rp - 0.01, "lim": None})
    return out


def runs(r: dict, base: float, wall_t: float = 0.20, planes=None) -> list:
    """The roof's runs (see above), as it drains."""
    dk = drain_kind(r)
    if dk == "hidden":
        return _hidden_runs(r, base)
    if dk == "parapet":
        return _parapet_runs(r, base)
    if r.get("kind") == "tower":
        # a TOWER (rooftower, 09/12/2026): one ring round its eaves
        from .rooftower import eave_run
        got = eave_run(r, base, wall_t)
        return [got] if got else []
    if planes is None:
        from . import roofplanes as RP
        planes = RP.roof_planes(r, base, wall_t)
    if dk == "valley":
        return _valley_runs(r, planes)
    if r.get("kind") == "profile":
        # a PROFILE roof (R3, 06/12/2026): its sloped eaves (a level stretch
        # in its middle — a monitor's top — none), and a spout at both ends
        # of each of its valleys, as a butterfly's
        sl = [p for p in planes if p.angle >= 0.5]
        return _eave_runs(sl or planes) + _profile_valleys(r, base, planes)
    return _eave_runs(planes)


def _profile_valleys(r, base, planes) -> list:
    from . import roofprofile as RPF
    if len(r.get("corners") or []) != 4 or not planes:
        return []
    P, _c, ux, _uy, A, _B = RPF.frame(r)
    X = A + float(r.get("go", r.get("overhang", 0.0)))
    t = float(r.get("t", 0.20))
    rp = diameter(r) / 2
    out = []
    for y, z in RPF.valleys(r):
        for sx in (-1.0, 1.0):
            e = P(sx * X, y, 0.0)[:2]
            zu = base + z
            zt = zu + t
            n = (sx * ux[0], sx * ux[1])
            out.append({"kind": "spout", "pts": [e], "closed": False,
                        "n": [n], "ztop": [zt], "zunder": [zu], "pt": 0.10,
                        "zs": zt - rp - 0.01, "lim": None})
    return out


# ── along a run ───────────────────────────────────────────────────────────

def _segs(run):
    """[(a, b, n, s0, length)] — a spout: []."""
    pts = run["pts"]
    k = len(pts)
    m = k if run["closed"] else k - 1
    out, s = [], 0.0
    for i in range(m):
        a, b = pts[i], pts[(i + 1) % k]
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        out.append((a, b, run["n"][i], s, ln))
        s += ln
    return out


def length(run) -> float:
    return sum(sg[4] for sg in _segs(run))


def _at(run, s):
    """(segment index, its t, the plan point) at ``s`` along the run."""
    sg = _segs(run)
    if not sg:
        return 0, 0.0, run["pts"][0]
    L = sum(x[4] for x in sg)
    if run["closed"]:
        s %= L
    s = min(max(s, 0.0), L)
    for i, (a, b, _n, s0, ln) in enumerate(sg):
        # (a corner belongs to the segment after it)
        if s < s0 + ln - 1e-9 or i == len(sg) - 1:
            t = min(max(s - s0, 0.0), ln)
            k = t / ln if ln > 1e-12 else 0.0
            return i, t, (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
    a, b, _n, s0, ln = sg[-1]
    return len(sg) - 1, ln, b


def _z_at(run, key, s):
    sg = _segs(run)
    if not sg:
        return run[key][0]
    i, t, _p = _at(run, s)
    k = len(run["pts"])
    za, zb = run[key][i], run[key][(i + 1) % k]
    ln = sg[i][4]
    return za + (zb - za) * (t / ln if ln > 1e-12 else 0.0)


def _convex(run) -> list:
    """The arc lengths of a closed run's outside corners."""
    sg = _segs(run)
    out = []
    for i in range(len(sg)):
        d0 = _sub(sg[i - 1][1], sg[i - 1][0])
        d1 = _sub(sg[i][1], sg[i][0])
        if d0[0] * d1[1] - d0[1] * d1[0] > 1e-9:
            out.append(sg[i][3])
    return out


def _fill(pos, L, closed) -> list:
    """Downpipes added where two are more than 2 × EVERY apart (each one
    takes up to EVERY of gutter, on its two sides)."""
    pos = sorted(pos)
    if not pos:
        return pos
    out = []
    pairs = list(zip(pos, pos[1:]))
    if closed:
        pairs.append((pos[-1], pos[0] + L))
    for a, b in pairs:
        out.append(a)
        g = b - a
        extra = math.ceil(g / (2 * EVERY) - 1e-9) - 1
        for k in range(1, extra + 1):
            out.append((a + g * k / (extra + 1)) % L if closed else
                       a + g * k / (extra + 1))
    if not closed:
        out.append(pos[-1])
    return sorted(out)


def auto_spots(run) -> list:
    """Where Auto puts a run's downpipes (arc lengths): one every 10 m of
    gutter — at its ends, at its outside corners — then spread."""
    if run["kind"] == "spout":
        return [0.0]
    L = length(run)
    if L < 1e-6:
        return []
    n = max(1, math.ceil(L / EVERY - 1e-9))
    if not run["closed"]:
        if n == 1:
            return [0.0]
        return _fill([L * k / (n - 1) for k in range(n)], L, False)
    cs = _convex(run)
    if not cs:
        return _fill([L * k / n for k in range(n)], L, True)
    if len(cs) <= n:
        return _fill(cs, L, True)
    got = [cs[0]]
    for k in range(1, n):
        want = (cs[0] + k * L / n) % L
        best = min((c for c in cs if c not in got),
                   key=lambda c: min(abs(c - want), L - abs(c - want)))
        got.append(best)
    return _fill(got, L, True)


def _walled(a, b, n, walls):
    """(lo, hi) along a→b with a wall behind it — None: no wall."""
    from shapely.geometry import Polygon
    if walls is None:
        return None
    strip = Polygon([a, b, _sub(b, _mul(n, REACH)), _sub(a, _mul(n, REACH))])
    try:
        got = walls.intersection(strip)
    except Exception:  # noqa: BLE001
        return None
    if got.is_empty or got.area < 1e-6:
        return None
    d = _sub(b, a)
    ln = math.hypot(*d) or 1.0
    tx = (d[0] / ln, d[1] / ln)
    ts = []
    for g in getattr(got, "geoms", [got]):
        if hasattr(g, "exterior"):
            ts += [_dot(_sub(p, a), tx) for p in g.exterior.coords]
    return (min(ts), max(ts)) if ts else None


def _wall_off(p, n, walls):
    """How far in from ``p`` the wall's face is, along −n — None: none."""
    from shapely.geometry import LineString, Point
    if walls is None:
        return None
    ray = LineString([p, _sub(p, _mul(n, REACH))])
    try:
        got = ray.intersection(walls.boundary)
    except Exception:  # noqa: BLE001
        return None
    if got.is_empty:
        return None
    pts = [g for g in getattr(got, "geoms", [got])]
    ds = [Point(p).distance(g) for g in pts]
    return min(ds) if ds else None


def _nearest_piece(a, b, n, walls, t):
    """Along a→b, the middle of the piece of ``walls`` behind it nearest
    ``t`` (a roof on beams: the COLUMN a downpipe goes down) — None."""
    from shapely.geometry import Polygon
    strip = Polygon([a, b, _sub(b, _mul(n, REACH)), _sub(a, _mul(n, REACH))])
    try:
        got = walls.intersection(strip)
    except Exception:  # noqa: BLE001
        return None
    d = _sub(b, a)
    ln = math.hypot(*d) or 1.0
    tx = (d[0] / ln, d[1] / ln)
    mids = []
    for g in getattr(got, "geoms", [got]):
        if hasattr(g, "exterior") and g.area > 1e-6:
            ts = [_dot(_sub(p, a), tx) for p in g.exterior.coords]
            mids.append((min(ts) + max(ts)) / 2)
    return min(mids, key=lambda m: abs(m - t)) if mids else None


def _cols(r: dict):
    """A roof ON BEAMS (roofbeams): the columns under its eaves, as one
    plan — where its downpipes go down. None: none (they go down free)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    for pts in r.get("_cols") or []:
        try:
            p = Polygon(pts).buffer(0)
        except Exception:  # noqa: BLE001
            continue
        if not p.is_empty:
            polys.append(p)
    return unary_union(polys) if polys else None


def _settle(run, s, walls, rp, one: bool = False):
    """A downpipe at ``s``, kept off the wall's corners: (s, plan point,
    outward n, wall offset or None). ``one``: ``walls`` are columns — it
    goes to the middle of the nearest one (a roof on beams)."""
    sg = _segs(run)
    if not sg:
        p, n = run["pts"][0], run["n"][0]
        return 0.0, p, n, _wall_off(p, n, walls)
    i, t, _p = _at(run, s)
    a, b, n, s0, ln = sg[i]
    lim = run.get("lim")
    if lim is not None:
        lo, hi = lim
        span = None
    else:
        span = _walled(a, b, n, walls)
        c = CORNER + rp
        lo, hi = (span[0] + c, span[1] - c) if span else (0.0, ln)
        mid = _nearest_piece(a, b, n, walls, t)             if one and walls is not None else None
        if mid is not None:
            lo = hi = mid
    lo, hi = max(lo, 0.0), min(hi, ln)
    t = (lo + hi) / 2 if hi < lo else min(max(t, lo), hi)
    k = t / ln if ln > 1e-12 else 0.0
    p = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
    if run["kind"] == "parapet" and run.get("lim") is not None:
        off = 0.0                      # (a hidden roof: its parapet = wall)
    else:
        off = _wall_off(p, n, walls)
    return s0 + t, p, n, off


def snap(rn, x, y):
    """(arc length, plan distance) of (x, y) taken onto a run."""
    from shapely.geometry import LineString, Point
    pts = rn["pts"]
    if len(pts) == 1:
        return 0.0, math.hypot(x - pts[0][0], y - pts[0][1])
    line = LineString(pts + ([pts[0]] if rn["closed"] else []))
    q = Point(x, y)
    return line.project(q), line.distance(q)


def layout(r: dict, base: float, wall_t: float = 0.20, planes=None) -> dict:
    """{"runs", "pipes": [{"run", "s", "p", "n", "off"}]} as built."""
    from shapely.geometry import Polygon
    rs = runs(r, base, wall_t, planes)
    beams = r.get("zmode") == "beams"
    try:
        walls = _cols(r) if beams else Polygon(r["corners"]).buffer(0)
        walls = walls if walls is not None and not walls.is_empty else None
    except Exception:  # noqa: BLE001
        walls = None
    mode = dp_mode(r)
    rp = diameter(r) / 2
    want = []                                   # (run index, s)
    if mode == "auto":
        for i, rn in enumerate(rs):
            want += [(i, s) for s in auto_spots(rn)]
    elif mode == "hand" and rs:
        for p in r.get("dps") or []:
            best = min(((i,) + snap(rn, p[0], p[1])
                        for i, rn in enumerate(rs)), key=lambda g: g[2])
            want.append((best[0], best[1]))
    pipes = []
    for i, s in want:
        s2, p, n, off = _settle(rs[i], s, walls, rp, one=beams)
        if any(q["run"] == i and math.hypot(q["p"][0] - p[0],
                                            q["p"][1] - p[1]) < 2 * rp + 0.02
               for q in pipes):
            continue                              # two in one place
        pipes.append({"run": i, "s": s2, "p": p, "n": n, "off": off})
    return {"runs": rs, "pipes": pipes}


# ── the gutter ────────────────────────────────────────────────────────────

def profile(kind: str, w: float) -> tuple:
    """((o, h) closed, counter-clockwise; its depth): o out from the
    fascia, h from 3 cm under the roof's top edge."""
    h0 = -UNDER
    if kind == "box":
        H = max(0.08, 0.75 * w)
        e = SHEET
        return ([(GAP, h0), (GAP, h0 - H), (GAP + w, h0 - H),
                 (GAP + w, h0), (GAP + w - e, h0), (GAP + w - e, h0 - H + e),
                 (GAP + e, h0 - H + e), (GAP + e, h0)], H)
    R = w / 2
    c = GAP + R
    k = 10
    outer = [(c + R * math.cos(math.pi + math.pi * j / k),
              h0 + R * math.sin(math.pi + math.pi * j / k))
             for j in range(k + 1)]
    ri = R - SHEET
    inner = [(c + ri * math.cos(2 * math.pi - math.pi * j / k),
              h0 + ri * math.sin(2 * math.pi - math.pi * j / k))
             for j in range(k + 1)]
    return outer + inner, R


def _drop(run, spots, level):
    L = length(run)

    def d(s):
        if level or not spots:
            return 0.0
        if run["closed"]:
            return FALL * min(min(abs(s - q), L - abs(s - q)) for q in spots)
        return FALL * min(abs(s - q) for q in spots)
    return d


def _stations(run, spots, level, w=0.15):
    """[(s, plan point, mitre vector, z of the profile's origin, n)] — no
    station but a corner within the gutter's width (+5 cm) of a corner:
    at an inside corner its mitred section would pass the next one."""
    sg = _segs(run)
    L = length(run)
    fixed = {sg_[3] for sg_ in sg}
    if not run["closed"]:
        fixed.add(L)
    keys = set(fixed)
    if not level and spots:
        keys |= set(spots)
        ss = sorted(spots)
        pairs = list(zip(ss, ss[1:]))
        if run["closed"]:
            pairs.append((ss[-1], ss[0] + L))
        else:
            keys |= {0.0, L}
        for a, b in pairs:
            keys.add(((a + b) / 2) % L if run["closed"] else (a + b) / 2)
    near = w + 0.05

    def by_corner(s):
        if s in fixed:
            return False
        for c in fixed:
            d = abs(s - c)
            if run["closed"]:
                d = min(d, L - d)
            if d < near:
                return True
        return False
    keys = {s for s in keys if not by_corner(s)}
    drop = _drop(run, spots, level)
    out = []
    corners = {round(sg_[3], 7): i for i, sg_ in enumerate(sg)}
    for s in sorted(keys):
        if out and s - out[-1][0] < 1e-4:
            continue
        i, t, p = _at(run, s)
        n = sg[i][2]
        m = n
        ci = corners.get(round(s, 7))
        if ci is not None and (run["closed"] or ci > 0):
            n0 = sg[ci - 1][2]
            n1 = sg[ci][2]
            den = 1.0 + _dot(n0, n1)
            if den > 1e-6:
                m = _mul(_add(n0, n1), 1.0 / den)
            p = sg[ci][0]
        z = _z_at(run, "ztop", s) - drop(s)
        out.append((s, p, m, z, n))
    if run["closed"] and out and L - out[-1][0] < 1e-4:
        out.pop()
    return out


def gutter_faces(r, run, spots) -> list:
    from . import structure as S
    kind = gutter_of(r)
    if kind is None or run["kind"] != "eave":
        return []
    prof, _depth = profile(kind, width(r))
    st = _stations(run, spots, bool(r.get("gtl")), width(r))
    if len(st) < 2:
        return []
    col = S.GUTTER_COLOR

    def ring(stn):
        _s, p, m, z, _n = stn
        return [(p[0] + o * m[0], p[1] + o * m[1], z + h) for o, h in prof]
    rings = [ring(x) for x in st]
    k = len(prof)
    faces = []
    pairs = list(range(len(st) - 1))
    if run["closed"]:
        pairs.append(len(st) - 1)
    sg = _segs(run)
    L = length(run)
    for i in pairs:
        j = (i + 1) % len(st)
        # the outward of the segment between the two stations
        si, _t, _p = _at(run, (st[i][0] + (st[j][0] if j else L)) / 2)
        n = sg[si][2]
        for q in range(k):
            (o0, h0), (o1, h1) = prof[q], prof[(q + 1) % k]
            out2 = (h1 - h0, -(o1 - o0))
            want = (out2[0] * n[0], out2[0] * n[1], out2[1])
            faces += _quad([rings[i][q], rings[i][(q + 1) % k],
                            rings[j][(q + 1) % k], rings[j][q]], want, col)
    if not run["closed"]:
        t0 = _unit(_sub(sg[0][1], sg[0][0]))
        t1 = _unit(_sub(sg[-1][1], sg[-1][0]))
        faces.append(_face(list(rings[0]), (-t0[0], -t0[1], 0.0), col))
        faces.append(_face(list(rings[-1]), (t1[0], t1[1], 0.0), col))
    return faces


# ── a downpipe ────────────────────────────────────────────────────────────

def pipe_path(r, run, pipe, spots, foot) -> list | None:
    """[(o, z)] in the downpipe's plane (o out from the run's line, along
    its n): from the gutter (or through the parapet) down to its shoe —
    None: no room for one."""
    rp = diameter(r) / 2
    off = pipe["off"]
    kind = run["kind"]
    s = pipe["s"]
    zu = _z_at(run, "zunder", s)
    if kind == "eave":
        gk = gutter_of(r)
        if gk is None:
            return None
        w = width(r)
        _prof, depth = profile(gk, w)
        drop = _drop(run, spots, bool(r.get("gtl")))(s)
        zb = _z_at(run, "ztop", s) - UNDER - depth - drop
        o_out = GAP + w / 2
        pre = [(o_out, zb + 0.01)]
        zc = min(zb, zu) - 0.06
    else:
        zs = run["zs"]
        # out through the parapet (the roof's end): a hidden roof's
        # parapet is the wall — the downpipe right at it
        o_out = OFF_WALL + rp if off is not None and off < 1e-6 \
            else 0.06 + rp
        pre =[(-run.get("pt", 0.10) - 0.06, zs), (o_out, zs)]
        zc = min(zs - rp, zu) - 0.08
    p = pipe["p"]
    n = pipe["n"]
    ow = o_out
    pts = list(pre)
    if off is not None:
        w_o = -off + OFF_WALL + rp
        h = o_out - w_o
        if h > 0.02:
            ow = w_o
    xw, yw = p[0] + ow * n[0], p[1] + ow * n[1]
    zf = foot(xw, yw, zc) if foot else 0.0
    zf = min(zf, zc - 0.40)
    if zc - (o_out - ow) < zf + 0.35:
        ow = o_out                           # too low for a swan neck
    if pts[-1][1] - zc > 1e-4:
        pts.append((o_out, zc))
    if abs(o_out - ow) > 1e-6:
        pts.append((ow, zc - (o_out - ow)))
    pts.append((ow, zf + 0.15))
    pts.append((ow + SHOE, zf + 0.05))
    if pts[-2][1] > pts[-3][1] - 1e-3:
        return None
    return pts


def pipe_faces(r, run, pipe, path) -> list:
    from . import structure as S
    rp = diameter(r) / 2
    p, n = pipe["p"], pipe["n"]
    t3 = (-n[1], n[0], 0.0)                      # along the run, level
    P = [(p[0] + o * n[0], p[1] + o * n[1], z) for o, z in path]
    Q = [P[0]]
    for q in P[1:]:
        if math.dist(q, Q[-1]) > 1e-5:
            Q.append(q)
    if len(Q) < 2:
        return []
    ds = [_unit(_sub(Q[i + 1], Q[i])) for i in range(len(Q) - 1)]

    def circle(c, d):
        b = _unit(_cross(d, t3))
        return [_add(c, _add(_mul(t3, rp * math.cos(2 * math.pi * k / SEG)),
                             _mul(b, rp * math.sin(2 * math.pi * k / SEG))))
                for k in range(SEG)]
    rings = [circle(Q[0], ds[0])]
    for i in range(1, len(Q) - 1):
        d0, d1 = ds[i - 1], ds[i]
        mn = _unit(_add(d0, d1))
        base = circle(Q[i], d0)
        den = _dot(mn, d0)
        rings.append([_add(q, _mul(d0, -_dot(mn, _sub(q, Q[i])) / den))
                      if abs(den) > 1e-9 else q for q in base])
    rings.append(circle(Q[-1], ds[-1]))
    col = S.GUTTER_COLOR
    faces = []
    for i in range(len(rings) - 1):
        c = Q[i]
        for k in range(SEG):
            a, b = rings[i][k], rings[i][(k + 1) % SEG]
            a2, b2 = rings[i + 1][k], rings[i + 1][(k + 1) % SEG]
            mid = _mul(_add(_add(a, b), _add(a2, b2)), 0.25)
            ax = _sub(mid, c)
            want = _sub(ax, _mul(ds[i], _dot(ax, ds[i])))
            faces += _quad([a, b, b2, a2], want, col)
    faces.append(_face(list(rings[0]), _mul(ds[0], -1.0), col))
    faces.append(_face(list(rings[-1]), ds[-1], col))
    return faces


# ── all of it ─────────────────────────────────────────────────────────────

def faces(r: dict, base: float, wall_t: float = 0.20) -> list:
    """The roof's gutters and downpipes ([] none). ``r["_foot"]`` — (x, y,
    z) → where a downpipe there ends (the build gives it: the ground, a
    roof below); none: the datum, 0.00."""
    if not active(r):
        return []
    try:
        lay = layout(r, base, wall_t)
    except Exception:  # noqa: BLE001 — a roof never fails for its gutter
        return []
    foot = r.get("_foot")
    if not callable(foot):
        foot = None
    out = []
    for i, rn in enumerate(lay["runs"]):
        spots = [q["s"] for q in lay["pipes"] if q["run"] == i]
        out += gutter_faces(r, rn, spots)
        for q in lay["pipes"]:
            if q["run"] != i:
                continue
            path = pipe_path(r, rn, q, spots, foot)
            if path:
                out += pipe_faces(r, rn, q, path)
    return out


def count(r: dict, base: float, wall_t: float = 0.20, foot=None) -> dict:
    """{"gutter_m", "pipes", "pipe_m"} — for the quantities."""
    out = {"gutter_m": 0.0, "pipes": 0, "pipe_m": 0.0}
    if not active(r):
        return out
    lay = layout(r, base, wall_t)
    for i, rn in enumerate(lay["runs"]):
        spots = [q["s"] for q in lay["pipes"] if q["run"] == i]
        if gutter_of(r) and rn["kind"] == "eave":
            out["gutter_m"] += length(rn)
        for q in lay["pipes"]:
            if q["run"] != i:
                continue
            path = pipe_path(r, rn, q, spots, foot)
            if path:
                out["pipes"] += 1
                out["pipe_m"] += sum(math.hypot(path[k + 1][0] - path[k][0],
                                                path[k + 1][1] - path[k][1])
                                     for k in range(len(path) - 1))
    return out


def count_in(doc: dict, elevations, r: dict) -> dict:
    """``count`` of a roof of the document, its downpipes down to where
    the build takes them."""
    from . import structure as S
    zero = {"gutter_m": 0.0, "pipes": 0, "pipe_m": 0.0}
    info = S.levels_info(doc, elevations)
    li = info.get(r.get("level"))
    if li is None or not active(r) or S.why_not(r) is not None:
        return zero
    wt = max((float(w["t"]) for w in doc.get("walls") or []
              if w["level"] == r["level"]), default=0.20)
    try:
        return count(r, S.roof_base(r, li), wt,
                     foot_fn(doc, elevations, r["id"]))
    except Exception:  # noqa: BLE001 — counted as none
        return zero


def foot_fn(doc: dict, elevations, rid: str):
    """(x, y, z) → where a downpipe of roof ``rid`` ends: on a roof below
    it (its top, the highest under z), else on the ground."""
    from . import roofplanes as RP
    from . import structure as S
    ground = S.ground_reader(doc)
    info = S.levels_info(doc, elevations)
    others = []
    for e in doc.get("structure") or []:
        if e.get("type") != "roof" or e.get("id") == rid \
                or e.get("level") not in info or S.why_not(e) is not None:
            continue
        lid = e["level"]
        wt = max((float(w["t"]) for w in doc.get("walls") or []
                  if w["level"] == lid), default=0.20)
        try:
            others.append(RP.roof_planes(e, S.roof_base(e, info[lid]), wt))
        except Exception:  # noqa: BLE001
            continue

    def foot(x, y, z):
        best = ground(x, y)
        for pls in others:
            zt = RP.roof_z_at(pls, x, y, top=True)
            if zt is not None and best < zt < z - 0.30:
                best = zt
        return best
    return foot
