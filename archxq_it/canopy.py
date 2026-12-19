# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A CANOPY, an awning, a PERGOLA (PLANO_TELHADOS_2.md, R4 — 07/12/2026,
his go for the whole plan: «na ordem e na forma que você desejar»).

A roof of its own kind (``kind: "canopy"``): a plate off a wall's outer
face — over a door, along a shopfront — falling outwards, at its own
height; or, with no wall, a pergola standing on its posts in the garden.

Its outline (``corners``) is a rectangle whose FIRST side (corner 0 → 1)
is on the wall's face (the canopy's back; a pergola's back too); it
reaches out ``D`` (its projection) from there. Its underside at the wall
is at ``zh`` over its level's floor (``roof_base``: the record's own
height, always), falling outwards at ``slope``.

The record (on top of a roof's):
    kind    "canopy"
    cwall   the wall it hangs on (its id) — None: a pergola on its posts
    ccov    "slab" | "glass" | "metal" | "slats": what it is made of —
            a concrete slab, glass on a steel frame, metal sheets on a
            steel frame, or a pergola's open slats on timber beams
    csup    "cantilever" | "brackets" | "rods" | "posts": what holds it —
            nothing but the wall, knee braces under it, tie rods up to the
            wall, posts down to the floor (a pergola: always posts)
    slope   0° to 15°, falling outwards
    t       a slab's thickness (5 to 40 cm)
    cfc     its steel's colour (``curtain.FRAMES``), cgc its glass's
    mribs, msheet   a metal canopy's real ribs (roofmetal)
Pure geometry, in the Lite too (it builds a Pro file's canopies)."""
from __future__ import annotations

import math

KIND = "canopy"
COVERS = ("slab", "glass", "metal", "slats")
SUPPORTS = ("cantilever", "brackets", "rods", "posts")
#: each covering's own defaults — a slab's 2° drip, glass on tie rods…
BY_COVER = {"slab": {"slope": 2.0, "csup": "cantilever"},
            "glass": {"slope": 5.0, "csup": "rods"},
            "metal": {"slope": 10.0, "csup": "brackets"},
            "slats": {"slope": 0.0, "csup": "posts"}}
SLOPE = (0.0, 15.0)
METAL_MIN = 3.0          # ° — sheets need their fall (5 %)
ZH = 2.40                # m — its underside over the floor, no door under it
OVER_OPENING = 0.20      # m — over the top of the door / window under it
#: the members (m): a steel frame's rails (a 100 × 50 tube), the panes'
#: bars every ≤ 1 m, posts, knee braces, tie rods (⌀ 16 mm)
RAIL_W, RAIL_D = 0.05, 0.10
BAR_STEP = 1.0
POST = 0.10
POST_STEP = 4.0          # m — a post at least every 4 m along its front
BRACE = 0.05
HOLD_STEP = 2.5          # m — a brace / a rod at least every 2.5 m
ROD_R = 0.008
ROD_TOP_GAP = 0.10      # m — the rods meet the wall this far under its top
ROD_MIN_RISE = 0.15     # m — and at least this far over the frame
SHEET_T = 0.05           # a metal canopy's sheets (a sandwich panel —
#                          thinner ones flicker from afar)
GLASS_T = 0.012
#: a pergola's timber: beams across (8 × 20 cm) on posts (12 × 12 cm),
#: slats out from the wall (4 × 14 cm) every 25 cm, 20 cm past the beam
BEAM_W, BEAM_D = 0.08, 0.20
TPOST = 0.12
SLAT_W, SLAT_D, SLAT_STEP, SLAT_OVER = 0.04, 0.14, 0.25, 0.20
IN_WALL = 0.001          # m — into the wall's face (nothing coplanar)
LIFT = 0.001             # m — a piece laid on another (nothing coplanar)
#: a pergola's timber — the roof's «Timber» material part
WOOD_COLOR = (0.62, 0.45, 0.30, 1.0)


def is_canopy(r: dict) -> bool:
    return (r or {}).get("kind") == KIND


def _f(e, k, lo, hi, dflt):
    try:
        v = float(e.get(k, dflt))
    except (TypeError, ValueError):
        v = dflt
    return round(min(max(v, lo), hi), 4)


def ccw(corners: list) -> list:
    """The outline counter-clockwise — its first side kept the back one
    (corner 0 → 1 on the wall, whichever way round it was drawn)."""
    c = [list(map(float, p[:2])) for p in corners]
    a = sum(c[i][0] * c[(i + 1) % 4][1] - c[(i + 1) % 4][0] * c[i][1]
            for i in range(4))
    return c if a >= 0 else [c[1], c[0], c[3], c[2]]


def clean(e: dict) -> dict:
    """A canopy's own keys as stored (``model``), over a roof's: always at
    its own height, no overhangs."""
    cov = e.get("ccov") if e.get("ccov") in COVERS else "slab"
    d = BY_COVER[cov]
    wall = e.get("cwall") if isinstance(e.get("cwall"), str) else None
    sup = e.get("csup") if e.get("csup") in SUPPORTS else d["csup"]
    if wall is None or cov == "slats":
        sup = "posts"             # (a pergola stands on its posts)
    lo = METAL_MIN if cov == "metal" else SLOPE[0]
    out = {"kind": KIND, "ccov": cov, "csup": sup, "cwall": wall,
           "slope": _f(e, "slope", lo, SLOPE[1], d["slope"]),
           "t": _f(e, "t", 0.05, 0.40, 0.12),
           "zmode": "own", "zh": _f(e, "zh", 0.5, 50.0, ZH),
           "overhang": 0.0, "go": 0.0,
           # its height on Auto (over the door under it) or typed: what its
           # window and its bar show (the height itself is ``zh``)
           "cauto": bool(e.get("cauto", False))}
    from . import curtain as CW
    out["cfc"] = e.get("cfc") if e.get("cfc") in CW.FRAMES else "dark"
    out["cgc"] = e.get("cgc") if e.get("cgc") in CW.GLASSES else "clear"
    if cov == "metal" and e.get("mribs"):
        from .roofmetal import SHEETS
        out["mribs"] = True
        out["msheet"] = e.get("msheet") if e.get("msheet") in SHEETS \
            else SHEETS[0]
    return out


def on_wall(w: dict, s0: float, s1: float, side: int, D: float) -> list:
    """Its outline on wall ``w``'s face ``side`` (+1 the face on the left
    of the wall's line, −1 the other), from ``s0`` to ``s1`` along its
    centre line, ``D`` out — its first side on that face."""
    from . import walls as W
    seg = W.centre(w)
    u, p0 = seg.u, seg.p0
    nr = (-u[1] * side, u[0] * side)
    h = float(w["t"]) / 2
    a, b = sorted((float(s0), float(s1)))

    def P(s, c):
        return [round(p0[0] + u[0] * s + nr[0] * c, 4),
                round(p0[1] + u[1] * s + nr[1] * c, 4)]
    return ccw([P(a, h), P(b, h), P(b, h + D), P(a, h + D)])


def auto_zh(w: dict, openings: list, s0: float, s1: float) -> float:
    """Its height over the floor: 20 cm over the highest door / window of
    wall ``w`` under it (from ``s0`` to ``s1``) — none: 2.40 m."""
    a, b = sorted((float(s0), float(s1)))
    tops = []
    for o in openings or ():
        if o.get("wall") != w.get("id"):
            continue
        try:
            c, half = float(o["pos"]), float(o["w"]) / 2
            top = float(o.get("sill", 0.0)) + float(o["h"])
        except (KeyError, TypeError, ValueError):
            continue
        if c + half > a + 1e-6 and c - half < b - 1e-6:
            tops.append(top)
    return round(max(tops) + OVER_OPENING, 3) if tops else ZH


def resized(r: dict, D: float) -> list:
    """Its outline ``D`` out (0.30–6 m) — its back side where it was."""
    (ox, oy), u, n, L, _D = frame(r)
    D = min(max(float(D), 0.30), 6.0)
    c = ccw(r["corners"])
    return [[round(p[0], 4), round(p[1], 4)] for p in (
        c[0], c[1], (c[1][0] + n[0] * D, c[1][1] + n[1] * D),
        (ox + n[0] * D, oy + n[1] * D))]


def auto_of(r: dict, doc: dict) -> float:
    """Its Auto height (``auto_zh``) where it is now, in ``doc`` — on no
    wall (a pergola), 2.40 m."""
    w = next((x for x in doc.get("walls") or ()
              if x.get("id") == r.get("cwall")), None)
    if w is None:
        return ZH
    from . import walls as W
    seg = W.centre(w)
    c = ccw(r["corners"])
    s = [seg.project(p)[0] * seg.L for p in (c[0], c[1])]
    return auto_zh(w, doc.get("openings") or [], s[0], s[1])


#: m — how far out a canopy reaches (its projection), and its length
PROJ = (0.30, 6.0)
MIN_L = 0.30


def sized(r: dict, L: float, D: float, keep: str = "start") -> list:
    """Its outline ``L`` long and ``D`` out — its back side on the same
    line; ``keep`` "start": corner 0 stays, "end": corner 1 stays."""
    (ox, oy), u, n, L0, _D = frame(r)
    c = ccw(r["corners"])
    if keep == "end":
        ox, oy = c[1][0] - u[0] * L, c[1][1] - u[1] * L
    a = (ox, oy)
    b = (ox + u[0] * L, oy + u[1] * L)
    return [[round(p[0], 4), round(p[1], 4)] for p in (
        a, b, (b[0] + n[0] * D, b[1] + n[1] * D),
        (a[0] + n[0] * D, a[1] + n[1] * D))]


def on_its_wall(r: dict, doc: dict) -> str | None:
    """Why its back side is not on its wall's length any more — None:
    it is (or it has no wall)."""
    w = next((x for x in (doc or {}).get("walls") or ()
              if x.get("id") == r.get("cwall")), None)
    if w is None:
        return None
    from . import walls as W
    try:
        seg = W.centre(w)
    except (KeyError, TypeError, ValueError):
        return None
    c = ccw(r["corners"])
    for p in c[:2]:
        f = seg.project(p)[0]
        if f < -1e-3 / max(seg.L, 1e-6) or f > 1 + 1e-3 / max(seg.L, 1e-6):
            return "Not past its wall's end"
    return None


def grip_points(r: dict, base: float) -> list:
    """Its grips: (key, world point, axis, value, tip) — how far out (its
    front), its two ends along the wall, its height; a pergola in the
    garden its back too."""
    g = dict(r, **clean(r))
    (ox, oy), u, n, L, D = frame(r)
    tan = math.tan(math.radians(float(g["slope"])))

    def P(x, y, z):
        return (ox + u[0] * x + n[0] * y, oy + u[1] * x + n[1] * y, z)
    zf = base - D * tan                             # its front's underside
    zm = base - D / 2 * tan
    out = [("cD", P(L / 2, D, zf), (n[0], n[1], 0.0), D,
            "How far out — drag its front"),
           ("cL1", P(L, D / 2, zm), (u[0], u[1], 0.0), L,
            "Its length — this end moves, the other stays"),
           ("cL0", P(0.0, D / 2, zm), (-u[0], -u[1], 0.0), L,
            "Its length — this end moves, the other stays"),
           ("cH", P(L / 2, min(0.25, D / 3), base - min(0.25, D / 3) * tan),
            (0.0, 0.0, 1.0), float(g["zh"]),
            "Its height — up / down (typed from now on)")]
    if g["cwall"] is None:
        out.append(("cB", P(L / 2, 0.0, base), (-n[0], -n[1], 0.0), D,
                    "Its back — this side moves, the front stays"))
    return out


def grip_moved(r: dict, key: str, v: float, doc: dict | None = None):
    """(its record with grip ``key`` at ``v``, why not or None)."""
    (ox, oy), u, n, L, D = frame(r)
    r = dict(r)
    v = float(v)
    if key in ("cD", "cB"):
        if not PROJ[0] - 1e-9 <= v <= PROJ[1] + 1e-9:
            return None, "From 30 cm to 6 m out"
        if key == "cD":
            r["corners"] = sized(r, L, v)
        else:                                   # the back: the front stays
            c = ccw(r["corners"])
            dd = v - D
            r["corners"] = [[round(c[0][0] - n[0] * dd, 4),
                             round(c[0][1] - n[1] * dd, 4)],
                            [round(c[1][0] - n[0] * dd, 4),
                             round(c[1][1] - n[1] * dd, 4)],
                            [round(c[2][0], 4), round(c[2][1], 4)],
                            [round(c[3][0], 4), round(c[3][1], 4)]]
    elif key in ("cL0", "cL1"):
        if v < MIN_L - 1e-9:
            return None, "At least 30 cm long"
        r["corners"] = sized(r, v, D, "start" if key == "cL1" else "end")
        why = on_its_wall(r, doc)
        if why:
            return None, why
    elif key == "cH":
        if not 0.5 <= v <= 50.0:
            return None, "Its height: 0.50 m to 50 m"
        r.update(zh=round(v, 3), cauto=False)
    else:
        return None, "Gone"
    r.update(clean(r))
    return r, None


def frame(r: dict):
    """(origin, u along the wall, n out of it, L its length, D its
    projection) — of its outline, counter-clockwise."""
    c = ccw(r["corners"])
    ox, oy = c[0]
    ux, uy = c[1][0] - ox, c[1][1] - oy
    L = math.hypot(ux, uy)
    u = (ux / L, uy / L) if L > 1e-9 else (1.0, 0.0)
    n = (-u[1], u[0])
    D = abs((c[3][0] - ox) * n[0] + (c[3][1] - oy) * n[1])
    return (ox, oy), u, n, L, D


# ── pieces in its frame: x along the wall, y out, z up ──────────────────

def _unit(v):
    m = math.sqrt(sum(a * a for a in v))
    return tuple(a / m for a in v) if m > 1e-12 else None


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _newell(loop):
    nx = ny = nz = 0.0
    k = len(loop)
    for i in range(k):
        a, b = loop[i], loop[(i + 1) % k]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx, ny, nz)


def _closed(loops, color, soft=False) -> list:
    """Faces of a closed solid, each turned outwards (from its middle)."""
    pts = [q for lp in loops for q in lp]
    m = tuple(sum(q[i] for q in pts) / len(pts) for i in range(3))
    out = []
    for lp in loops:
        c = tuple(sum(q[i] for q in lp) / len(lp) for i in range(3))
        n = _newell(lp)
        if sum(n[i] * (c[i] - m[i]) for i in range(3)) < 0:
            lp = list(reversed(lp))
        f = {"loop": [tuple(q) for q in lp], "holes": [], "color": color}
        if soft:
            f["soft"] = True
        out.append(f)
    return out


def _bar(p, q, w, h, color, up=(0.0, 0.0, 1.0), cut=None,
         cut_q=None) -> list:
    """A straight member from ``p`` to ``q`` (its axis), ``w`` wide and
    ``h`` deep (``h`` along ``up`` as far as it can) — its ``p`` end cut on
    the plane ``cut``, its ``q`` end on ``cut_q`` (``_cut``)."""
    d = _unit(tuple(q[i] - p[i] for i in range(3)))
    if d is None:
        return []
    s = _unit(_cross(d, up)) or _unit(_cross(d, (1.0, 0.0, 0.0)))
    t = _cross(s, d)

    def ring(o):
        return [tuple(o[i] + s[i] * a * w / 2 + t[i] * b * h / 2
                      for i in range(3))
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    a, b = _cut(ring(p), d, cut), _cut(ring(q), d, cut_q)
    loops = [a, list(reversed(b))] + [[a[i], a[(i + 1) % 4],
                                       b[(i + 1) % 4], b[i]]
                                      for i in range(4)]
    return _closed(loops, color)


def _rod(p, q, rad, color, sides=8, cut=None) -> list:
    """A round rod (``sides`` facets, drawn smooth)."""
    d = _unit(tuple(q[i] - p[i] for i in range(3)))
    if d is None:
        return []
    s = _unit(_cross(d, (0.0, 0.0, 1.0))) or (1.0, 0.0, 0.0)
    t = _cross(s, d)

    def ring(o):
        return [tuple(o[i] + rad * (math.cos(a) * s[i] + math.sin(a) * t[i])
                      for i in range(3))
                for a in (2 * math.pi * k / sides for k in range(sides))]
    a, b = _cut(ring(p), d, cut), ring(q)
    sides_ = [[a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]]
              for i in range(sides)]
    caps = _closed([a, list(reversed(b))] + sides_, color)
    for f in caps[2:]:
        f["soft"] = True
    return caps


def _cut(ring, d, cut):
    """A member's end ``ring`` slid along its axis ``d`` onto the plane
    ``cut`` = (a point, its normal) — a brace's foot flat on the wall."""
    if cut is None:
        return ring
    o, nrm = cut
    k = sum(d[i] * nrm[i] for i in range(3))
    if abs(k) < 1e-9:
        return ring
    return [tuple(c[i] + d[i] * sum((o[j] - c[j]) * nrm[j]
                                    for j in range(3)) / k
                  for i in range(3)) for c in ring]


def _box(P, x0, x1, y0, y1, z0, z1, color) -> list:
    """An upright box in the canopy's frame."""
    lo = [P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0)]
    hi = [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)]
    loops = [lo, hi] + [[lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]]
                        for i in range(4)]
    return _closed(loops, color)


def _plate(P, x0, x1, y0, y1, zb, dz, color) -> list:
    """A plate between x0…x1 and y0…y1, its underside ``zb(y)``, ``dz``
    thick (vertically)."""
    a = [P(x0, y0, zb(y0)), P(x1, y0, zb(y0)), P(x1, y1, zb(y1)),
         P(x0, y1, zb(y1))]
    b = [(q[0], q[1], q[2] + dz) for q in a]
    loops = [a, b] + [[a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]]
                      for i in range(4)]
    return _closed(loops, color)


def _spread(a: float, b: float, step: float, inset: float) -> list:
    """Points from ``a + inset`` to ``b − inset``, at most ``step`` apart
    (both ends always)."""
    a, b = a + inset, b - inset
    if b - a < 1e-6:
        return [(a + b) / 2]
    n = max(1, math.ceil((b - a) / step - 1e-9))
    return [a + (b - a) * k / n for k in range(n + 1)]


def faces(r: dict, base: float) -> list:
    """The canopy's faces: its underside at the wall at ``base`` (the
    level's floor + ``zh``)."""
    from . import curtain as CW
    from . import structure as S
    g = dict(r, **clean(r))
    (ox, oy), u, n, L, D = frame(r)
    if L < 0.05 or D < 0.05:
        return []
    z0 = base - float(g["zh"])                  # its level's floor
    tan = math.tan(math.radians(float(g["slope"])))

    def P(x, y, z):
        return (ox + u[0] * x + n[0] * y, oy + u[1] * x + n[1] * y, z)

    cov, sup = g["ccov"], g["csup"]
    cos = math.cos(math.atan(tan))
    # ``zh`` is its LOWEST point at the wall — what one walks under: the
    # frame's underside (a slab's own); its covering on top of the frame
    under = {"slab": 0.0, "slats": BEAM_D + LIFT}.get(cov, RAIL_D)

    def zl(y):                                  # its lowest underside
        return base - y * tan

    def zb(y):                                  # its covering's underside
        return zl(y) + under / cos
    wall = g["cwall"] is not None
    y0 = -IN_WALL if wall else 0.0
    steel = CW.FRAMES.get(g["cfc"], CW.FRAMES["dark"])
    out = []
    xs = None                       # the bars a brace / a rod meets
    # its QUANTITIES (lot 3), when asked for: ``r["_count"]`` (a dict)
    cnt = g.get("_count") if isinstance(g.get("_count"), dict) else None

    def count(key, v):
        if cnt is not None:
            cnt[key] = cnt.get(key, 0) + v
    count("area", L * D / cos)                  # (along its slope)
    # ── what it is made of: its covering, the frame under it ─────────
    if cov == "slab":
        out += _plate(P, 0.0, L, y0, D, zb, g["t"] / cos, S.FLAT_COLOR)
        top = g["t"]
        count("vol", L * D / cos * g["t"])
    elif cov in ("glass", "metal"):
        fb = zl                                 # the frame's underside
        # its rails: round its outline (the back one on the wall)
        out += _plate(P, 0.0, L, y0, RAIL_W, fb, RAIL_D / cos, steel)
        out += _plate(P, 0.0, L, D - RAIL_W, D, fb, RAIL_D / cos, steel)
        # its bars out from the wall: a glass one's every ≤ 1 m (a pane
        # between two), a metal one's rafters every ≤ 2.5 m
        xs = _spread(0.0, L, BAR_STEP if cov == "glass" else HOLD_STEP,
                     RAIL_W / 2)
        count("frame_m", 2 * L)
        for x in xs:                           # (its ends: the side rails)
            out += _plate(P, x - RAIL_W / 2, x + RAIL_W / 2,
                          RAIL_W + LIFT, D - RAIL_W - LIFT, fb,
                          RAIL_D / cos, steel)
            count("frame_m", (D - 2 * RAIL_W) / cos)
        if cov == "metal":
            # purlins across, at most 1 m apart, under the sheets
            for y in _spread(RAIL_W, D - RAIL_W, BAR_STEP, 0.0)[1:-1]:
                out += _plate(P, RAIL_W + LIFT, L - RAIL_W - LIFT,
                              y - RAIL_W / 2, y + RAIL_W / 2, fb,
                              RAIL_D / cos, steel)
                count("frame_m", L - 2 * RAIL_W)

        def cb(y):                              # the covering's underside
            return zb(y) + LIFT
        if cov == "glass":
            gc = CW.GLASSES.get(g["cgc"], CW.GLASSES["clear"])
            out += _plate(P, 0.0, L, y0, D, cb, GLASS_T / cos, gc)
            top = GLASS_T
            count("glass", L * D / cos)
        else:
            sheet = _plate(P, 0.0, L, y0, D, cb, SHEET_T / cos,
                           S.METAL_COLOR)
            out += sheet
            top = SHEET_T
            count("sheets", L * D / cos)
            if g.get("mribs"):
                from . import roofmetal as RM
                tops = [f for f in sheet
                        if _unit(_newell(f["loop"]))[2] > 0.05]
                for f in tops:
                    out += RM.ribs_on(f, g.get("msheet", RM.SHEETS[0]))
    else:                                       # «slats»: a pergola
        top = 0.0
        out += _pergola(P, L, D, zb, cos, wall, z0, count)
    # ── what holds it ───────────────────────────────────────────────────
    if cov == "slats":
        return out                              # (its posts: _pergola)
    if sup == "posts":
        # under its front edge (a pergola of glass: its back one too)
        ys = [D - POST / 2] if wall else [POST / 2, D - POST / 2]
        for y in ys:
            for x in _spread(0.0, L, POST_STEP, POST / 2):
                zt = zl(y + POST / 2) - LIFT
                out += _box(P, x - POST / 2, x + POST / 2, y - POST / 2,
                            y + POST / 2, z0, zt, steel)
                count("posts", 1)
                count("post_m", zt - z0)
        return out
    # braces and rods: under / over its bars (a slab's anywhere), at
    # most 2.5 m apart, both ends — never into a door's / window's glass
    holds = _spread(0.0, L, HOLD_STEP, 0.10) if xs is None \
        else _thin(xs, HOLD_STEP)
    # (their feet cut flat on a plane 1 mm into the wall's face)
    face = (P(0.0, -IN_WALL, 0.0), (-n[0], -n[1], 0.0))
    if sup == "brackets" and wall:
        k = min(0.6 * D, 1.2)                   # (45°: out as it comes down)
        holds = _clear(holds, L, g.get("_gaps"), z0,
                       zl(0.0) - k, zl(0.0), BRACE)
        for x in holds:
            if xs is not None and all(abs(x - b) > RAIL_W for b in xs):
                # slid off a door: a bar of its own over it, out from
                # the wall
                out += _plate(P, x - RAIL_W / 2, x + RAIL_W / 2,
                              RAIL_W + LIFT, D - RAIL_W - LIFT, zl,
                              RAIL_D / cos, steel)
                count("frame_m", (D - 2 * RAIL_W) / cos)
        # (their top cut flat on the frame's underside, 1 mm into its bar
        # — his video 43, 14/12/2026: cut square, it stopped ~2 cm under
        # it, a gap seen from below)
        hn = _unit((n[0] * tan, n[1] * tan, 1.0))
        for x in holds:
            hi = P(x, k, zl(k) - BRACE * 0.75)
            lo = P(x, -IN_WALL, zl(0.0) - k)
            out += _bar(lo, hi, BRACE, BRACE, steel, cut=face,
                        cut_q=(P(x, k, zl(k) + LIFT), hn))
            count("braces", 1)
            count("brace_m", math.dist(lo, hi))
    elif sup == "rods" and wall:
        rise = max(0.75 * D, 0.40)
        wt = g.get("_wtop")
        if wt is not None:
            # never above its wall's top (12/12/2026, How-To 11: over a
            # 2.10 m door on a 3 m wall they rose into the roof's eaves) —
            # 10 cm under it, at least 15 cm over its frame
            rise = max(min(rise, float(wt) - ROD_TOP_GAP
                           - (zb(0.0) + top / cos)), ROD_MIN_RISE)
        zr = zb(0.0) + top / cos + rise         # where they meet the wall
        holds = _clear(holds, L, g.get("_gaps"), z0, zr - 0.05, zr + 0.05,
                       2 * ROD_R)
        for x in holds:
            yf = D - RAIL_W / 2 if cov != "slab" else D - 0.08
            a = P(x, yf, zb(yf) + top / cos + ROD_R)
            b = P(x, -IN_WALL, zb(0.0) + top / cos + rise)
            out += _rod(b, a, ROD_R, steel, cut=face)
            count("rods", 1)
            count("rod_m", math.dist(a, b))
    return out


def count(r: dict, doc: dict, base: float, li: dict | None = None) -> dict:
    """Its quantities (lot 3), as it is built: {"area" (m², along its
    slope), "vol" (a slab's m³), "glass", "sheets" (m²), "frame_m" (its
    steel frame), "braces", "brace_m", "rods", "rod_m", "posts", "post_m",
    "slats", "slat_m", "beam_m"} — only those it has. ``li``: its level's
    (structure.levels_info) — its rods under its wall's top."""
    c: dict = {}
    faces(dict(r, _count=c, _gaps=gaps(r, doc),
               _wtop=wall_top(r, doc, li)), base)
    return c


def wall_top(r: dict, doc: dict, li: dict | None) -> float | None:
    """The top of its wall (absolute z — the build hands it to ``faces``
    as ``_wtop``: its tie rods meet the wall under it) — None: no wall, or
    no level to read it from."""
    if li is None or not r.get("cwall"):
        return None
    w = next((x for x in doc.get("walls") or ()
              if x.get("id") == r.get("cwall")), None)
    if w is None:
        return None
    try:
        if w.get("height", "level") == "level":
            return float(li["under"])
        return float(li["z0"]) + float(w["height"])
    except (KeyError, TypeError, ValueError):
        return None


#: m — a brace's / a rod's foot that far off a door's / window's edge
CLEAR = 0.10


def gaps(r: dict, doc: dict) -> list:
    """The doors and windows of its wall in its frame: (x0, x1, z low,
    z high) — x along it from its corner 0, z over its level's floor (the
    build hands them to ``faces`` as ``_gaps``)."""
    w = next((x for x in doc.get("walls") or ()
              if x.get("id") == r.get("cwall")), None)
    if w is None or w.get("kind", "line") != "line":
        return []
    from . import walls as W
    try:
        seg = W.centre(w)
    except (KeyError, TypeError, ValueError):
        return []
    (ox, oy), u, _n, _L, _D = frame(r)
    out = []
    for o in doc.get("openings") or ():
        if o.get("wall") != w["id"]:
            continue
        try:
            c, half = float(o["pos"]), float(o["w"]) / 2
            lo = float(o.get("sill", 0.0) or 0.0)
            hi = lo + float(o["h"])
        except (KeyError, TypeError, ValueError):
            continue
        xs = []
        for s in (c - half, c + half):
            px = seg.p0[0] + seg.u[0] * s
            py = seg.p0[1] + seg.u[1] * s
            xs.append((px - ox) * u[0] + (py - oy) * u[1])
        out.append((min(xs), max(xs), lo, hi))
    return out


def _clear(holds: list, L: float, gaps_, z0: float, za: float, zb: float,
           width: float) -> list:
    """``holds`` (x along it) whose foot on the wall, from ``za`` to ``zb``
    high, is off every door / window (``gaps_``, over the floor ``z0``):
    one in an opening slides to its nearer side — none free: dropped."""
    if not gaps_:
        return holds
    pad = width / 2 + CLEAR
    lo_x, hi_x = min(0.10, L / 2), max(L - 0.10, L / 2)
    hit = [(a - pad, b + pad) for a, b, zl_, zh_ in gaps_
           if z0 + zl_ < zb and z0 + zh_ > za]

    def off(x):                     # off every door / window
        return not any(a < x < b for a, b in hit)

    def free(x):                    # (one slid: still under it)
        return lo_x - 1e-9 <= x <= hi_x + 1e-9 and off(x)
    out = []
    for x in holds:
        if not off(x):
            tries = sorted((e for a, b in hit for e in (a, b) if free(e)),
                           key=lambda e: abs(e - x))
            if not tries:
                continue
            x = tries[0]
        if all(abs(x - y) > 0.20 for y in out):
            out.append(x)
    return sorted(out)


def _thin(xs: list, step: float) -> list:
    """Of ``xs`` (in order), the fewest at most ``step`` apart — both
    ends kept."""
    out = [xs[0]]
    for i in range(1, len(xs)):
        if i == len(xs) - 1 or xs[i + 1] - out[-1] > step + 1e-9:
            out.append(xs[i])
    return out


def _pergola(P, L, D, zb, cos, wall, z0, count=lambda k, v: None) -> list:
    """A pergola's timber: the slats out from the wall on the beams across,
    the beams on posts (no post at the wall: a ledger on it)."""
    out = []
    wood = WOOD_COLOR

    def sb(y):                                  # the slats' underside
        return zb(y)

    def bb(y):                                  # the beams' underside
        return zb(y) - BEAM_D / cos - LIFT
    # the slats: from the wall (or the back) to the front, every 25 cm
    for x in _spread(0.0, L, SLAT_STEP, SLAT_W / 2):
        out += _plate(P, x - SLAT_W / 2, x + SLAT_W / 2,
                      -IN_WALL if wall else 0.0, D, sb, SLAT_D / cos, wood)
        count("slats", 1)
        count("slat_m", D / cos)
    # the beams across: the front one 20 cm in, the back one on the wall
    # (a ledger) or 20 cm in, posts under them
    yf = D - SLAT_OVER - BEAM_W / 2
    beams = [yf]
    if wall:
        out += _plate(P, 0.0, L, -IN_WALL, BEAM_W, bb, BEAM_D / cos, wood)
        count("beam_m", L)
    else:
        beams.insert(0, SLAT_OVER + BEAM_W / 2)
    for y in beams:
        out += _plate(P, 0.0, L, y - BEAM_W / 2, y + BEAM_W / 2, bb,
                      BEAM_D / cos, wood)
        count("beam_m", L)
        for x in _spread(0.0, L, POST_STEP, TPOST / 2):
            zt = bb(y + TPOST / 2) - LIFT
            out += _box(P, x - TPOST / 2, x + TPOST / 2, y - TPOST / 2,
                        y + TPOST / 2, z0, zt, wood)
            count("posts", 1)
            count("post_m", zt - z0)
    return out
