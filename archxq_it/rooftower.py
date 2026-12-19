"""A TOWER's roof (PLANO_TELHADO_TORRE_VIGAS T, 09/12/2026): over a round
room, one profile turned round its centre.

THREE FORMS, one engine:

* **Cone** — the spire, straight from the eaves to its tip;
* **Bell** — the bellcast spire of the towers (his drawing, 09/12): its
  sides curved in, steeper up high, flaring out at the eaves;
* **Dome** — a cupola, round over the top.

TWO WAYS ROUND (his drawing): **Smooth** — round, one surface (its faces
soft); **Faceted** — «a tall basket, an octagon»: a pyramid of 6, 8, 12
or 16 sides standing round the round wall, its hips drawn. A dome is
smooth only.

The record (a roof's, ``kind: "tower"``) keeps the outline it stands on
(``corners``: the walls' outer face, a circle) and::

    "tform"   "cone" | "bell" | "dome"
    "tsides"  0 (smooth) | 6 | 8 | 12 | 16
    "tip"     "none" | "ball" | "spike"   the finial
    "slope"   the pitch of the line from the walls' outer edge to the tip
    "overhang", "t", "cover" ("metal": standing seams down to the tip)

Its underside passes through the walls' outer top edge (every roof's
rule); the overhang carries the profile's tangent on out past the wall.
"""
from __future__ import annotations

import math

KIND = "tower"
FORMS = ("cone", "bell", "dome")
SIDES = (0, 6, 8, 12, 16)
TIPS = ("none", "ball", "spike")
DEFAULTS = {"tform": "cone", "tsides": 0, "tip": "ball"}
#: a new tower's pitch (a spire is steep)
SLOPE = 55.0
#: a smooth one's segments: one every ``CHORD`` m round its eaves, within
SEG_MIN, SEG_MAX, CHORD = 48, 144, 0.25
#: steps up a curved profile (a bell, a dome)
STEPS = 16
#: a bell: z = H·(BELL·u + (1 − BELL)·u²), u = 0 at the wall, 1 at the tip
BELL = 0.45
#: a dome: an ellipse's half-width, in radii (its eaves below its widest)
DOME_K = 1.25
#: a circle fitted within this (m): a round room
ROUND_TOL = 0.01
FINIAL_COLOR = (0.30, 0.31, 0.33, 1.0)
#: the bar's Opening / Roof window / Chimney / Dormer / Solar on a tower
WHY = ("A tower's roof takes no openings, roof windows, chimneys, dormers "
       "or solar panels")
#: metal: a standing seam every SEAM m round the eaves, SEAM_H high
SEAM, SEAM_H, SEAM_W = 0.50, 0.025, 0.03


def is_tower(r: dict | None) -> bool:
    return (r or {}).get("kind") == KIND


def form(r: dict) -> str:
    return r.get("tform") if r.get("tform") in FORMS else DEFAULTS["tform"]


def sides(r: dict) -> int:
    n = r.get("tsides", 0)
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = 0
    if form(r) == "dome" or n not in SIDES:
        return 0
    return n


def tip(r: dict) -> str:
    return r.get("tip") if r.get("tip") in TIPS else DEFAULTS["tip"]


def clean(e: dict) -> dict:
    """A tower's own keys, checked — {}: not a tower."""
    if e.get("kind") != KIND:
        return {}
    out = {"tform": form(e), "tip": tip(e)}
    out["tsides"] = sides(dict(e, tform=out["tform"]))
    return out


# ---- the circle -----------------------------------------------------------------

def circle(corners) -> tuple | None:
    """(cx, cy, R) of an outline — its centre and mean radius — None: not
    an outline."""
    try:
        from shapely.geometry import Polygon
        poly = Polygon([tuple(p[:2]) for p in corners])
        if poly.is_empty or poly.area < 1e-6:
            return None
        c = poly.centroid
        cx, cy = c.x, c.y
    except Exception:  # noqa: BLE001
        return None
    ds = [math.hypot(p[0] - cx, p[1] - cy) for p in corners]
    return cx, cy, sum(ds) / len(ds)


def is_round(corners, tol: float = ROUND_TOL) -> tuple | None:
    """(cx, cy, R) when the outline is a circle (every corner within
    ``tol`` of it, 12 corners at least) — None: it is not."""
    if not corners or len(corners) < 12:
        return None
    got = circle(corners)
    if got is None:
        return None
    cx, cy, R = got
    if R < 0.3:
        return None
    if all(abs(math.hypot(p[0] - cx, p[1] - cy) - R) <= tol
           for p in corners):
        return got
    return None


def round_of(corners) -> tuple | None:
    """(cx, cy, R) a non-round outline turned into a tower stands on: a
    SQUARE — the old square roof over a round wall — its inscribed circle;
    any other, the circle round it (its mean corner distance)."""
    got = circle(corners)
    if got is None or len(corners) != 4:
        return got
    sides_ = [math.dist(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    if max(sides_) - min(sides_) <= 0.05 * max(sides_):
        return got[0], got[1], sum(sides_) / 8
    return got


def ring(cx, cy, R, n: int = 96) -> list:
    """A circle as an outline (CCW), for a tower's corners."""
    return [[round(cx + R * math.cos(2 * math.pi * i / n), 4),
             round(cy + R * math.sin(2 * math.pi * i / n), 4)]
            for i in range(n)]


# ---- the profile ----------------------------------------------------------------

def _shape(r: dict, R: float):
    """(F, dF): the underside's height over the walls' edge at a distance
    d from the axis (0 ≤ d ≤ R; F(R) = 0) and its slope dF/dd."""
    th = math.radians(min(max(float(r.get("slope", SLOPE)), 5.0), 75.0))
    H = R * math.tan(th)
    f = form(r)
    if f == "bell":
        def F(d):
            u = (R - d) / R
            return H * (BELL * u + (1 - BELL) * u * u)

        def dF(d):
            u = (R - d) / R
            return -H / R * (BELL + 2 * (1 - BELL) * u)
        return F, dF
    if f == "dome":
        A = DOME_K * R
        B = H / (1 - math.sqrt(1 - 1 / DOME_K ** 2))
        zc = H - B

        def F(d):
            return zc + B * math.sqrt(max(1 - (d / A) ** 2, 0.0))

        def dF(d):
            s = math.sqrt(max(1 - (d / A) ** 2, 1e-9))
            return -B * d / (A * A) / s
        return F, dF
    k = math.tan(th)
    return (lambda d: (R - d) * k), (lambda d: -k)


def profile(r: dict, R: float, wall_t: float = 0.20):
    """(under, top): the underside's and the top's profile, [(d, z)] from
    the eaves in to the axis (z over the walls' outer top edge)."""
    F, dF = _shape(r, R)
    o = max(float(r.get("overhang", 0.5)), 0.0)
    t = float(r.get("t", 0.20))
    curved = form(r) != "cone"
    ds = [R + o] if o > 1e-6 else []
    ds.append(R)
    wi = R - min(max(wall_t, 0.0), 0.8 * R)
    n = STEPS if curved else 1
    inner = sorted({R * (1 - i / n) for i in range(1, n + 1)}
                   | ({wi} if wi < R - 1e-6 else set()), reverse=True)
    ds += [d for d in inner if d < R - 1e-9]
    if ds[-1] > 1e-9:
        ds.append(0.0)
    k = dF(R)

    def z(d):
        return F(d) if d <= R else k * (d - R)     # the eave: its tangent

    def slope(d):
        return dF(d) if d <= R else k
    under = [(d, z(d)) for d in ds]
    top = []
    for d, zz in under:
        s = slope(d)
        n_ = math.hypot(s, 1.0)
        top.append((d - t * s / n_, zz + t / n_))
    # the top's tip ON the axis: its first segment carried in to d = 0
    if top[-1][0] > 1e-9 and len(top) >= 2:
        (d1, z1), (d0, z0) = top[-2], top[-1]
        if abs(d1 - d0) > 1e-9:
            zt = z0 + (z1 - z0) * (0.0 - d0) / (d1 - d0)
            while len(top) >= 2 and top[-1][0] <= 1e-9:
                top.pop()
            top.append((0.0, max(zt, z0)))
    if form(r) == "dome":
        top[-1] = (0.0, F(0.0) + t)
    return under, top


def height(r: dict, R: float | None = None) -> float:
    """Its tip's top over the walls' outer top edge."""
    if R is None:
        got = circle(r["corners"])
        R = got[2] if got else 1.0
    return profile(r, R)[1][-1][1]


# ---- the faces ------------------------------------------------------------------

def _segments(r: dict, R: float) -> int:
    n = sides(r)
    if n:
        return n
    o = max(float(r.get("overhang", 0.5)), 0.0)
    return int(min(max(math.ceil(2 * math.pi * (R + o) / CHORD), SEG_MIN),
                   SEG_MAX))


def _ring(cx, cy, d, n, faceted, z) -> list:
    """A station's ring: n points round the axis at distance d (faceted:
    the polygon's corners, d its apothem), at height z."""
    if d <= 1e-9:
        return [(cx, cy, z)] * n
    out = []
    for i in range(n):
        if faceted:
            a = (2 * i + 1) * math.pi / n
            rr = d / math.cos(math.pi / n)
        else:
            a = 2 * math.pi * i / n
            rr = d
        out.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z))
    return out


def _quad(a, b, c, d) -> list:
    """A quad, or the triangle it is at the axis (two corners one)."""
    pts = [a, b, c, d]
    out = []
    for p in pts:
        if not out or math.dist(p, out[-1]) > 1e-9:
            out.append(p)
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 1e-9:
        out.pop()
    return out if len(out) >= 3 else []


def faces(r: dict, base: float, wall_t: float = 0.20) -> list:
    """Its faces: the covering (top), the underside, the eaves' edge, the
    wedge over the wall's top, the finial — metal: its standing seams."""
    from . import structure as S
    got = circle(r["corners"])
    if got is None:
        return []
    cx, cy, R = got
    under, top = profile(r, R, wall_t)
    n = _segments(r, R)
    faceted = sides(r) > 0
    soft = not faceted
    fine = faceted and form(r) != "cone"
    metal = r.get("cover") == "metal"
    top_c = S.METAL_COLOR if metal else S.ROOF_COLOR
    G = (cx, cy, n, faceted, soft, fine)
    out = []
    if layered(r):
        # IN LAYERS (its Layers tab, a market's card): each a shell of its
        # own; a framed core: radial RAFTERS and their insulation
        out += _layered(r, G, base, R, wall_t, under, top, top_c)
    else:
        out += _shell(G, base, under, top, top_c, S.ROOF_COLOR)
    # the wedge over the ROUND wall's top, up to the roof: its inner face
    # (and faceted, its outer one too — the facets meet the circle only at
    # their middles)
    wi = R - min(max(wall_t, 0.0), 0.8 * R)
    m = n if not faceted else max(SEG_MIN, n * 6)
    for rad, inward in ((wi, True), (R, False)):
        if rad <= 1e-6:
            continue
        pts = []
        for i in range(m):
            a = 2 * math.pi * i / m
            d = rad * math.cos(_off_facet(a, sides(r))) if faceted else rad
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a),
                        base + _top_at(under, d)))
        for i in range(m):
            k = (i + 1) % m
            p, q = pts[i], pts[k]
            if p[2] - base < 1e-4 and q[2] - base < 1e-4:
                continue                       # (no gap there)
            lp, lq = (p[0], p[1], base), (q[0], q[1], base)
            loop = [lq, lp, p, q] if inward else [lp, lq, q, p]
            loop = _quad(*loop)
            if loop:
                out.append({"loop": loop, "holes": [],
                            "color": S.GABLE_COLOR, "curve": True})
    if metal:
        out += _seams(r, cx, cy, R, top, base, n, faceted)
    out += _finial(r, cx, cy, base + top[-1][1])
    return out


def _shell(G, base, lo, hi, c_top, c_under, bottom=True) -> list:
    """A shell between two profiles (lo under hi): its top, its underside
    (``bottom``) and its eaves' edge, square to the slope."""
    cx, cy, n, faceted, soft, fine = G
    rings_t = [_ring(cx, cy, d, n, faceted, base + z) for d, z in hi]
    rings_u = [_ring(cx, cy, d, n, faceted, base + z) for d, z in lo]
    out = []

    def add(loop, color):
        if len(loop) >= 3:
            f = {"loop": loop, "holes": [], "color": color}
            if soft:
                f["soft"] = True
            elif fine:
                f["fine"] = True
            out.append(f)
    for j in range(len(rings_t) - 1):
        a, b = rings_t[j], rings_t[j + 1]
        for i in range(n):
            k = (i + 1) % n
            add(_quad(a[i], a[k], b[k], b[i]), c_top)
    if bottom:
        for j in range(len(rings_u) - 1):
            a, b = rings_u[j], rings_u[j + 1]
            for i in range(n):
                k = (i + 1) % n
                add(_quad(b[i], b[k], a[k], a[i]), c_under)
    a, b = rings_u[0], rings_t[0]
    for i in range(n):
        k = (i + 1) % n
        f = {"loop": [a[i], a[k], b[k], b[i]], "holes": [],
             "color": c_under}
        f["curve" if soft else "fine"] = True
        out.append(f)
    return out


def layered(r: dict) -> bool:
    """Built in its layers: two or more of them, or a framed core."""
    from . import structure as S
    from .framing import clean_frame
    return len(S.roof_layers(r)) > 1 or clean_frame(r.get("frame")) \
        is not None


def _curve(r, R, wall_t, under, h):
    """The profile ``h`` over its underside, square to it."""
    return under if h <= 1e-9 else profile(dict(r, t=h), R, wall_t)[1]


def _area(hi, n, faceted) -> float:
    """A profile's surface, round the axis (faceted: its n facets)."""
    tot = 0.0
    for (d0, z0), (d1, z1) in zip(hi, hi[1:]):
        sl = math.hypot(d1 - d0, z1 - z0)
        if faceted:
            tot += n * math.tan(math.pi / n) * (d0 + d1) * sl
        else:
            tot += math.pi * (d0 + d1) * sl
    return tot


def _volume(lo, hi, n, faceted) -> float:
    """Between two profiles, round the axis (their heights at each d)."""
    d_e = lo[0][0]
    steps = 60
    tot = 0.0
    for i in range(steps):
        d = d_e * (i + 0.5) / steps
        tot += 2 * math.pi * d * max(_top_at(hi, d) - _top_at(lo, d), 0.0)
    tot *= d_e / steps
    if faceted:
        tot *= n * math.tan(math.pi / n) / math.pi
    return tot


def _layered(r, G, base, R, wall_t, under, top, top_c) -> list:
    """Its layers, top to bottom, each a shell — the core framed: radial
    rafters (on the hips too), a hub where they meet at the tip, the
    insulation between them. ``r["_count"]``: its quantities."""
    from . import layerview as LV
    from . import structure as S
    from .framing import FILL_COLOR, clean_frame
    cx, cy, n, faceted, soft, fine = G
    ls = S.roof_layers(r)
    t = float(r.get("t", 0.20))
    k = t / (sum(float(L["t"]) for L in ls) or t)
    hid = LV.indexes(ls, r.get("_hide"))
    keys = set(r.get("_hide") or ())
    fr = clean_frame(r.get("frame"))
    core = next((i for i, L in enumerate(ls) if L["role"] == "core"), 0)
    cnt = r.get("_count") if isinstance(r.get("_count"), dict) else None
    nL = len(ls)
    area = _area(top, n, faceted)
    out = []
    h = t
    for i, L in enumerate(ls):
        lo = 0.0 if i == nL - 1 else h - float(L["t"]) * k
        if cnt is not None:
            cnt.setdefault("layers", []).append((L, area))
        if i == core and fr is not None:
            above = i > 0 and i - 1 not in hid
            below = i < nL - 1 and i + 1 not in hid
            z0 = lo + (0.001 if below else 0.0)
            z1 = h - (0.001 if above else 0.0)
            c_lo = _curve(r, R, wall_t, under, z0)
            c_hi = _curve(r, R, wall_t, under, z1)
            if fr["fill"] == "insulation" and LV.FILL not in keys:
                out += _shell(G, base, c_lo, c_hi, FILL_COLOR, FILL_COLOR)
            # (inside the insulation: seen when it is hidden or empty)
            got = _rafters(r, G, base, _curve(r, R, wall_t, under, z0 + 0.002),
                           _curve(r, R, wall_t, under, z1 - 0.002), fr, R)
            if LV.STUDS not in keys:
                out += got["faces"]
            if cnt is not None:
                fill = 0.0
                if fr["fill"] == "insulation":
                    fill = max(_volume(c_lo, c_hi, n, faceted)
                               - got["volume"], 0.0)
                cnt.update(rafters=got["n"], rafter_m=got["m"], ridge_m=0.0,
                           fill=fill, kind=fr["kind"], depth=(h - lo))
        elif i not in hid:
            nxt = i + 1
            # (its underside: the next one's top — not over a framed core)
            foot = not (nxt < nL and nxt not in hid
                        and not (nxt == core and fr is not None))
            color = top_c if i == 0 else S.roof_layer_color(i)
            out += _shell(G, base, _curve(r, R, wall_t, under, lo),
                          _curve(r, R, wall_t, under, h), color, color,
                          bottom=foot)
        h = lo
    return out


def _out(loop, inside) -> list:
    """The loop turned to face away from ``inside``."""
    nx, ny, nz = _newell(loop)
    c = [sum(p[i] for p in loop) / len(loop) for i in range(3)]
    if nx * (c[0] - inside[0]) + ny * (c[1] - inside[1]) + \
            nz * (c[2] - inside[2]) < 0:
        return list(reversed(loop))
    return loop


def _rafters(r, G, base, lo, hi, fr, R) -> dict:
    """The core's radial RAFTERS between ``lo`` and ``hi``: one every
    ``s`` round the wall's top (faceted: as many on each facet, one on
    each hip), from the eaves in to where they crowd — a HUB there, the
    core's tip in timber. {"faces", "n", "m" (their length along the
    slope), "volume"}."""
    from . import structure as S
    cx, cy, n, faceted, soft, fine = G
    w, sp = float(fr["w"]), float(fr["s"])
    ns = sides(r)
    m = max(int(math.ceil(2 * math.pi * R / sp)), 4)
    a0 = 0.0
    if ns:
        m = ns * max(1, int(math.ceil(m / ns)))
        a0 = math.pi / ns                          # (one on each hip)
    d_e = lo[0][0]
    d_hub = min(max(1.5 * w * m / (2 * math.pi), 0.06), 0.5 * d_e)
    ds = sorted({d for d, _z in lo + hi if d_hub < d < d_e}
                | {d_hub, d_e}, reverse=True)

    def apo(x, y):
        rr = math.hypot(x - cx, y - cy)
        if not ns:
            return rr
        return rr * math.cos(_off_facet(math.atan2(y - cy, x - cx), ns))
    out, total, vol = [], 0.0, 0.0
    for j in range(m):
        a = a0 + 2 * math.pi * j / m
        u = (math.cos(a), math.sin(a))
        v = (-u[1], u[0])
        c = math.cos(_off_facet(a, ns)) if ns else 1.0
        rows = []
        for dd in ds:
            rho = dd / c
            px, py = cx + u[0] * rho, cy + u[1] * rho
            L = (px - v[0] * w / 2, py - v[1] * w / 2)
            Rr = (px + v[0] * w / 2, py + v[1] * w / 2)
            # (the lower top, the higher bottom: never through a facet)
            zt = min(_top_at(hi, apo(*L)), _top_at(hi, apo(*Rr)))
            zb = max(_top_at(lo, apo(*L)), _top_at(lo, apo(*Rr)))
            if zt - zb < 0.005:
                zt = zb + 0.005
            rows.append((L, Rr, base + zb, base + zt))
        if len(rows) < 2:
            continue
        mid = (sum(q[0][0] + q[1][0] for q in rows) / (2 * len(rows)),
               sum(q[0][1] + q[1][1] for q in rows) / (2 * len(rows)),
               sum(q[2] + q[3] for q in rows) / (2 * len(rows)))
        for (L0, R0, b0, t0), (L1, R1, b1, t1) in zip(rows, rows[1:]):
            ins = ((L0[0] + R1[0]) / 2, (L0[1] + R1[1]) / 2,
                   (b0 + t0 + b1 + t1) / 4)
            for loop in (
                    [(L0[0], L0[1], t0), (R0[0], R0[1], t0),
                     (R1[0], R1[1], t1), (L1[0], L1[1], t1)],
                    [(L0[0], L0[1], b0), (L1[0], L1[1], b1),
                     (R1[0], R1[1], b1), (R0[0], R0[1], b0)],
                    [(L0[0], L0[1], b0), (L0[0], L0[1], t0),
                     (L1[0], L1[1], t1), (L1[0], L1[1], b1)],
                    [(R0[0], R0[1], b0), (R1[0], R1[1], b1),
                     (R1[0], R1[1], t1), (R0[0], R0[1], t0)]):
                out.append({"loop": _out(loop, ins), "holes": [],
                            "color": S.RAFTER_COLOR, "fine": True})
            pl = math.dist(((L0[0] + R0[0]) / 2, (L0[1] + R0[1]) / 2),
                           ((L1[0] + R1[0]) / 2, (L1[1] + R1[1]) / 2))
            total += math.hypot(pl, (b1 + t1 - b0 - t0) / 2)
            # (its plan × its height: the sloped planes it lies between)
            vol += pl * w * ((t0 - b0) + (t1 - b1)) / 2
        for L_, R_, b_, t_ in (rows[0], rows[-1]):
            out.append({"loop": _out([(L_[0], L_[1], b_), (R_[0], R_[1], b_),
                                      (R_[0], R_[1], t_), (L_[0], L_[1], t_)],
                                     mid),
                        "holes": [], "color": S.RAFTER_COLOR})
    # the HUB: the core within d_hub, in timber
    lo_h = [(d_hub, _top_at(lo, d_hub))] + [(d, z) for d, z in lo
                                            if d < d_hub - 1e-9]
    hi_h = [(d_hub, _top_at(hi, d_hub))] + [(d, z) for d, z in hi
                                            if d < d_hub - 1e-9]
    if lo_h[-1][0] > 1e-9:
        lo_h.append((0.0, _top_at(lo, 0.0)))
    if hi_h[-1][0] > 1e-9:
        hi_h.append((0.0, _top_at(hi, 0.0)))
    hub_n = n if faceted else 16
    out += _shell((cx, cy, hub_n, faceted, soft, fine), base, lo_h, hi_h,
                  S.RAFTER_COLOR, S.RAFTER_COLOR)
    vol += _volume(lo_h, hi_h, hub_n, faceted)
    return {"faces": out, "n": m, "m": total, "volume": vol}


def _off_facet(a: float, n: int) -> float:
    """How far (radians) the plan direction ``a`` is off its facet's
    middle — the facets' normals at 2πk/n."""
    step = 2 * math.pi / n
    return (a + step / 2) % step - step / 2


def _top_at(top, d) -> float:
    """The top's height at a distance d from the axis (its profile's
    distances, eaves → axis, going down)."""
    pts = sorted(top)
    if d <= pts[0][0]:
        return pts[0][1]
    for (d0, z0), (d1, z1) in zip(pts, pts[1:]):
        if d0 <= d <= d1:
            return z0 + (z1 - z0) * (d - d0) / (d1 - d0) if d1 > d0 else z0
    return pts[-1][1]


def _seams(r, cx, cy, R, top, base, n, faceted) -> list:
    """Metal: a standing seam every SEAM m round the eaves, down the
    roof from the eaves to where they crowd at the tip."""
    from . import structure as S
    d_e = top[0][0]
    count = max(int(round(2 * math.pi * d_e / SEAM)), 8)
    if faceted:
        count = max(count // n, 1) * n
    d_min = max(count * SEAM_W * 2.5 / (2 * math.pi), 0.12)
    ds = sorted({d for d, _z in top if d_min < d <= d_e} | {d_min, d_e},
                reverse=True)
    out = []
    for i in range(count):
        a = 2 * math.pi * (i + 0.5) / count
        u = (math.cos(a), math.sin(a))
        v = (-u[1], u[0])
        c = math.cos(_off_facet(a, n)) if faceted else 1.0
        rows = []
        for s in ds:
            p = (cx + u[0] * s, cy + u[1] * s)
            z = base + _top_at(top, s * c)
            rows.append(((p[0] - v[0] * SEAM_W / 2, p[1] - v[1] * SEAM_W / 2,
                          z), (p[0], p[1], z + SEAM_H),
                         (p[0] + v[0] * SEAM_W / 2, p[1] + v[1] * SEAM_W / 2,
                          z)))
        for (l0, m0, r0), (l1, m1, r1) in zip(rows, rows[1:]):
            out.append({"loop": [l0, m0, m1, l1], "holes": [],
                        "color": S.METAL_RIB_COLOR})
            out.append({"loop": [m0, r0, r1, m1], "holes": [],
                        "color": S.METAL_RIB_COLOR})
    return out


def _finial(r, cx, cy, z) -> list:
    """Its tip: none, a ball on a rod, or a spike."""
    kind = tip(r)
    if kind == "none":
        return []
    out = []

    def lathe(prof, segs=12):
        rings = [[(cx + rad * math.cos(2 * math.pi * i / segs),
                   cy + rad * math.sin(2 * math.pi * i / segs), z + h)
                  for i in range(segs)] for rad, h in prof]
        for a, b in zip(rings, rings[1:]):
            for i in range(segs):
                k = (i + 1) % segs
                q = _quad(a[i], a[k], b[k], b[i])
                if q:
                    out.append({"loop": q, "holes": [],
                                "color": FINIAL_COLOR, "soft": True})
    if kind == "spike":
        lathe([(0.0, -0.05), (0.045, -0.05), (0.045, 0.05), (0.0, 0.85)])
    else:
        lathe([(0.0, -0.05), (0.022, -0.05), (0.022, 0.30)])
        rb, zc = 0.09, 0.30 + 0.09
        prof = [(0.022, 0.30)] + [
            (rb * math.sin(math.pi * i / 8),
             zc - rb * math.cos(math.pi * i / 8)) for i in range(1, 9)]
        lathe(prof)
    return out


# ---- over the walls: which round walls are towers -------------------------------

def split(walls: list) -> tuple[list, list]:
    """([(cx, cy, R, wall)], the other walls): the ROUND walls standing
    out of the rest (a tower on a house's corner, a round room alone) —
    R their outer face. One wholly inside the others (a round room in a
    house, under its roof) is left with them."""
    from . import structure as S
    rounds = [w for w in walls if w.get("kind") == "circle"]
    if not rounds:
        return [], list(walls)
    rest = [w for w in walls if w.get("kind") != "circle"]
    try:
        from shapely.geometry import Point, Polygon
        from shapely.ops import unary_union
        house = unary_union([Polygon(lp) for lp in S.inside_walls_all(rest)]
                            ) if rest else None
    except Exception:  # noqa: BLE001
        house = None
    towers, inner = [], []
    for w in rounds:
        try:
            loops = S.inside_walls_all([w])
        except Exception:  # noqa: BLE001
            loops = []
        got = circle(loops[0]) if loops else None
        if got is None:
            inner.append(w)
            continue
        cx, cy, R = got
        if house is not None and not house.is_empty:
            disc = Point(cx, cy).buffer(R, 64)
            if disc.difference(house).area < 0.10 * disc.area:
                inner.append(w)            # (under the house's roof)
                continue
        towers.append((cx, cy, R, w))
    return towers, rest + inner


# ---- the roofs round a tower: cut at its wall ------------------------------------

_CACHE: dict = {}


def settle(doc: dict) -> None:
    """Every other roof of a level with a TOWER: «_tcut», the towers'
    round walls it reaches into — cut there, the two never through each
    other (read with the document, never kept)."""
    roofs = [e for e in doc.get("structure") or [] if e.get("type") == "roof"]
    towers = {}
    for e in roofs:
        if is_tower(e):
            got = circle(e.get("corners") or [])
            if got is not None:
                towers.setdefault(e.get("level"), []).append(got)
    for e in roofs:
        if is_tower(e) or e.get("kind") == "canopy":
            continue
        mine = towers.get(e.get("level"))
        if not mine:
            e.pop("_tcut", None)
            continue
        key = (tuple(map(tuple, e["corners"])), float(e.get("overhang", 0)),
               float(e.get("go", e.get("overhang", 0))), tuple(mine))
        if key not in _CACHE:
            if len(_CACHE) > 256:
                _CACHE.clear()
            _CACHE[key] = _reaches(e, mine)
        got = _CACHE[key]
        if got:
            e["_tcut"] = [list(c) for c in got]
        else:
            e.pop("_tcut", None)


def _reaches(r: dict, towers: list) -> list:
    try:
        from shapely.geometry import Point, Polygon
        reach = max(float(r.get("overhang", 0.5)),
                    float(r.get("go", r.get("overhang", 0.5)))) + 0.05
        poly = Polygon([tuple(p) for p in r["corners"]]).buffer(
            reach, join_style=2)
    except Exception:  # noqa: BLE001
        return []
    return [(round(cx, 4), round(cy, 4), round(R, 4)) for cx, cy, R in towers
            if poly.intersects(Point(cx, cy).buffer(R - 0.01, 32))]


def _newell(loop):
    nx = ny = nz = 0.0
    for i, p in enumerate(loop):
        q = loop[(i + 1) % len(loop)]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
    return nx, ny, nz


def cut_out(faces: list, circles: list) -> list:
    """``faces`` with every round wall in ``circles`` [(cx, cy, R)] taken
    out of them, in plan — sloped faces lifted back on their plane, the
    upright ones (fascias, gable ends) cut in a band where the wall's
    cylinder crosses their plane."""
    if not circles:
        return faces
    from shapely.geometry import Point, Polygon, box
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    discs = unary_union([Point(cx, cy).buffer(R + 0.002, 96)
                         for cx, cy, R in circles])
    out = []
    for f in faces:
        loop = f["loop"]
        holes = f.get("holes") or []
        nx, ny, nz = _newell(loop)
        na = math.sqrt(nx * nx + ny * ny + nz * nz)
        if na < 1e-12:
            out.append(f)
            continue
        nx, ny, nz = nx / na, ny / na, nz / na
        if abs(nz) > 0.05:
            # a sloped face: in plan, lifted back on its plane
            try:
                poly = Polygon([p[:2] for p in loop],
                               [[p[:2] for p in h] for h in holes])
                if not poly.is_valid:
                    poly = poly.buffer(0)
            except Exception:  # noqa: BLE001
                out.append(f)
                continue
            if not poly.intersects(discs):
                out.append(f)
                continue
            p0 = loop[0]
            dd = nx * p0[0] + ny * p0[1] + nz * p0[2]

            def lift(q, dd=dd, nx=nx, ny=ny, nz=nz):
                return (q[0], q[1], (dd - nx * q[0] - ny * q[1]) / nz)
            rest = poly.difference(discs)
            for g in getattr(rest, "geoms", [rest]):
                if g.geom_type != "Polygon" or g.area < 1e-6:
                    continue
                g = orient(g, 1.0 if nz > 0 else -1.0)
                out.append(dict(f, loop=[lift(q) for q in
                                         list(g.exterior.coords)[:-1]],
                                holes=[[lift(q) for q in
                                        list(h.coords)[:-1]]
                                       for h in g.interiors]))
            continue
        # an upright face: (s, z) along it
        hl = math.hypot(nx, ny) or 1.0
        hx, hy = nx / hl, ny / hl
        ux, uy = -hy, hx
        p0 = loop[0]

        def sz(q, p0=p0, ux=ux, uy=uy):
            return ((q[0] - p0[0]) * ux + (q[1] - p0[1]) * uy, q[2])
        band = []
        for cx, cy, R in circles:
            dist = abs((cx - p0[0]) * hx + (cy - p0[1]) * hy)
            if dist >= R:
                continue
            sc = (cx - p0[0]) * ux + (cy - p0[1]) * uy
            h = math.sqrt(R * R - dist * dist)
            band.append(box(sc - h, -1e4, sc + h, 1e4))
        if not band:
            out.append(f)
            continue
        try:
            poly = Polygon([sz(q) for q in loop],
                           [[sz(q) for q in h] for h in holes])
            if not poly.is_valid:
                poly = poly.buffer(0)
        except Exception:  # noqa: BLE001
            out.append(f)
            continue
        cutter = unary_union(band)
        if not poly.intersects(cutter):
            out.append(f)
            continue
        sign = 1.0 if Polygon([sz(q) for q in loop]).exterior.is_ccw else -1.0

        def back(q, p0=p0, ux=ux, uy=uy):
            return (p0[0] + ux * q[0], p0[1] + uy * q[0], q[1])
        rest = poly.difference(cutter)
        for g in getattr(rest, "geoms", [rest]):
            if g.geom_type != "Polygon" or g.area < 1e-6:
                continue
            g = orient(g, sign)
            out.append(dict(f, loop=[back(q) for q in
                                     list(g.exterior.coords)[:-1]],
                            holes=[[back(q) for q in list(h.coords)[:-1]]
                                   for h in g.interiors]))
    return out


def inside_another(loop, loops) -> bool:
    """A loop standing inside another of ``loops`` (a round room in a
    house: under the house's roof, none of its own)."""
    try:
        from shapely.geometry import Polygon
        me = Polygon(loop)
        for other in loops:
            if other is loop:
                continue
            o = Polygon(other)
            if o.area > me.area and o.buffer(0.01).contains(me):
                return True
    except Exception:  # noqa: BLE001
        return False
    return False


#: a smooth tower's gutter: lengths round it
GUTTER_SEG = 36


def eave_run(r: dict, base: float, wall_t: float = 0.20) -> dict | None:
    """Its eaves as ONE closed gutter run (roofdrain's): a ring round the
    tower — smooth: its segments; faceted: one side per facet."""
    got = circle(r["corners"])
    if got is None:
        return None
    cx, cy, R = got
    under, top = profile(r, R, wall_t)
    faceted = sides(r) > 0
    # smooth: a coarser ring than the roof's — a gutter bent in 36 lengths
    # (3 cm off its eave at the most on a 4 m tower), its faces a third
    n = _segments(r, R) if faceted else GUTTER_SEG
    pts = [p[:2] for p in _ring(cx, cy, under[0][0], n, faceted, 0.0)]
    normals = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        normals.append((dy / ln, -dx / ln))
    return {"kind": "eave", "pts": pts, "closed": True, "n": normals,
            "ztop": [base + top[0][1]] * n,
            "zunder": [base + under[0][1]] * n, "lim": None}
