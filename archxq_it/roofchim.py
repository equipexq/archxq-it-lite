# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CHIMNEYS — R5 lot 2 of PLANO_TELHADOS_2.md (07/12/2026, his go: «Sim,
chaminé»).

A chimney belongs to the roof it comes out of (``chim`` in the roof's
record, as its roof windows — roofcut.py): clicked on a slope with the
roof bar's «Chimney», it goes up through the roof, the roof cut round it
by R1's engine (closed, its rafters trimmed, a truss never cut — refused
at the click), 1 mm off its faces.

* **Masonry** (w × d, its sides along the slope's eaves): a solid shaft,
  its FLUE open at the top (a crown round it), and its CAP — none, a
  concrete **slab** on four piers, or a little **hood** (two slopes).
* **Metal flue** (⌀): a steel pipe, its cone cap on three legs.
* Its **top**: Auto — 60 cm over the highest point of the roof within 3 m
  of it (the market's rule) — or typed, over where it comes out.
* **Down to**: the level's floor (a real chimney, from its fireplace) or
  the roof (a stack only, just under the roof).
* A flashing round it, lying on the roof (one slope under it).

The record, each one: {"x", "y" (its middle, in plan), "a" (°, its width
along), "k" ("masonry" | "metal"), "w", "d" (m — a flue: w = d = ⌀),
"cap" ("none" | "slab" | "hood"), "down" ("floor" | "roof"), "top" (None:
Auto, else m over its highest way out)}.
Pure geometry (no Qt): the Lite builds a Pro file's chimneys."""
from __future__ import annotations

import math

KINDS = ("masonry", "metal")
CAPS = ("none", "slab", "hood")
DOWNS = ("floor", "roof")
#: the sizes they are built in (m): masonry w × d, a metal flue's ⌀
MASONRY_SIZES = ((0.45, 0.45), (0.45, 0.60), (0.60, 0.60), (0.60, 0.90),
                 (0.90, 0.90))
FLUE_SIZES = (0.15, 0.20, 0.25, 0.30)
DEFAULTS = {"k": "masonry", "w": 0.60, "d": 0.60, "cap": "slab",
            "down": "floor", "top": None}
MAS_RANGE = (0.30, 2.00)
FLUE_RANGE = (0.10, 0.50)
TOP_RANGE = (0.30, 10.0)
#: the market's rule: this much over the highest roof within RULE_R
RULE_UP = 0.60
RULE_R = 3.00
WALL = 0.10              # m, a masonry shaft's wall round its flue
FLUE_DEEP = 0.60         # m, the flue seen open from the top
PIPE_T = 0.01            # m, a metal flue's wall
PIER = 0.10              # m, a cap's pier (square)
PIER_H = 0.20            # m, the gap under a cap (the smoke's way out)
CAP_T = 0.06             # m, a slab cap
CAP_OV = 0.05            # m, a cap past the shaft, all round
HOOD = 35.0              # °, a hood's slopes
FLASH = 0.06             # m, the flashing round it, on the roof
FLASH_H = 0.02           # m, … its thickness
UNDER = 0.05             # m, a stack («Down to: roof») under the roof
EPS = 0.001              # m, nothing coplanar
SEGS = 24                # a metal flue's sides
#: their colours: the shaft (the «Chimney» part), the caps, flue and
#: flashing (the «Chimney cap and flue» part — materials.roof_part)
MASONRY_COLOR = (0.62, 0.33, 0.25, 1.0)
CAP_COLOR = (0.35, 0.36, 0.38, 1.0)
WHY_GLASS = "A glass roof takes no chimney — make it Solid first"
WHY_NEAR = ("It runs into another chimney, a dormer or a roof window — 5 cm "
            "apart at least")


def _clamp(v, lo, hi, d):
    try:
        return min(max(float(v), lo), hi)
    except (TypeError, ValueError):
        return d


def clean_one(c: dict) -> dict | None:
    """One chimney's keys, kept in range — None: not a chimney."""
    try:
        x, y = round(float(c["x"]), 4), round(float(c["y"]), 4)
    except (TypeError, ValueError, KeyError):
        return None
    k = c.get("k") if c.get("k") in KINDS else DEFAULTS["k"]
    if k == "metal":
        w = d = round(_clamp(c.get("w"), *FLUE_RANGE, 0.20), 4)
    else:
        w = round(_clamp(c.get("w"), *MAS_RANGE, DEFAULTS["w"]), 4)
        d = round(_clamp(c.get("d"), *MAS_RANGE, DEFAULTS["d"]), 4)
    out = {"x": x, "y": y, "a": round(_clamp(c.get("a"), -360.0, 360.0,
                                             0.0), 3),
           "k": k, "w": w, "d": d,
           "cap": c.get("cap") if c.get("cap") in CAPS else DEFAULTS["cap"],
           "down": c.get("down") if c.get("down") in DOWNS
           else DEFAULTS["down"]}
    if c.get("top") is not None:
        out["top"] = round(_clamp(c.get("top"), *TOP_RANGE, 1.0), 4)
    return out


def clean(lst) -> list:
    return [g for g in (clean_one(c) for c in lst or []
                        if isinstance(c, dict)) if g is not None]


# ── its plan ──────────────────────────────────────────────────────────────

def _axes(c):
    a = math.radians(float(c.get("a", 0.0)))
    return (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))


def _local(c):
    """F(s, t, h) → world: s along its width, t along its depth."""
    u, v = _axes(c)
    x, y = float(c["x"]), float(c["y"])

    def F(s, t, h):
        return (x + s * u[0] + t * v[0], y + s * u[1] + t * v[1], h)
    return F


def outline(c, grow: float = 0.0):
    """Its plan (shapely), grown by ``grow`` all round."""
    from shapely.geometry import Polygon
    if c.get("k") == "metal":
        r = float(c["w"]) / 2 + grow
        return Polygon([(float(c["x"]) + r * math.cos(2 * math.pi * i / SEGS),
                         float(c["y"]) + r * math.sin(2 * math.pi * i / SEGS))
                        for i in range(SEGS)])
    F = _local(c)
    hw, hd = float(c["w"]) / 2 + grow, float(c["d"]) / 2 + grow
    return Polygon([F(s, t, 0.0)[:2] for s, t in
                    ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))])


def _flue(c):
    """Its flue's plan (open at the top)."""
    from shapely.geometry import Polygon
    if c.get("k") == "metal":
        return outline(c, -PIPE_T)
    F = _local(c)
    hw = max(float(c["w"]) / 2 - WALL, 0.03)
    hd = max(float(c["d"]) / 2 - WALL, 0.03)
    return Polygon([F(s, t, 0.0)[:2] for s, t in
                    ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))])


# ── its heights ───────────────────────────────────────────────────────────

def _pts(g):
    from .roofcut import _polys
    out = []
    for p in _polys(g):
        out += list(p.exterior.coords)[:-1]
    return out


def _over(planes, shape):
    """[(plane, its part under ``shape``)]."""
    got = []
    for pl in planes:
        try:
            part = pl.poly.intersection(shape)
        except Exception:  # noqa: BLE001
            continue
        if not part.is_empty and part.area > 1e-9:
            got.append((pl, part))
    return got


def _top(pl, x, y):
    return pl.z(x, y) + pl.dz


def way_out(c, planes):
    """(lowest underside, highest top) of the roof where it comes out —
    None: it comes out of no slope."""
    got = _over(planes, outline(c, EPS))
    if not got:
        return None
    lo = min(pl.z(x, y) for pl, part in got for x, y in _pts(part))
    hi = max(_top(pl, x, y) for pl, part in got for x, y in _pts(part))
    return lo, hi


def top_z(c, planes, base: float) -> float:
    """Its top: Auto — RULE_UP over the highest roof within RULE_R of it
    (where it comes out included) —, or ``top`` over its highest way
    out."""
    out = way_out(c, planes)
    hi = base if out is None else out[1]
    if c.get("top") is not None:
        return hi + float(c["top"])
    near = _over(planes, outline(c, RULE_R))
    far = max((_top(pl, x, y) for pl, part in near for x, y in _pts(part)),
              default=hi)
    return max(far, hi) + RULE_UP


def bottom_z(c, planes, base: float, z0) -> float:
    """Its foot: the level's floor (``z0``), or just under the roof."""
    if c.get("down", "floor") == "floor" and z0 is not None:
        return float(z0)
    out = way_out(c, planes)
    return (base if out is None else out[0]) - UNDER


def span(c, planes, base: float, z0) -> tuple:
    """(foot, top) — its top at least 30 cm over its foot."""
    zb = bottom_z(c, planes, base, z0)
    return zb, max(top_z(c, planes, base), zb + 0.30)


# ── its faces ─────────────────────────────────────────────────────────────

def _face(color, want, loop, holes=()):
    from .roofcut import _face as RF
    return RF(color, want, loop, [list(h) for h in holes])


def _ring(g):
    from shapely.geometry.polygon import orient
    return list(orient(g, 1.0).exterior.coords)[:-1]


def _shaft(c, zb, zt, color) -> list:
    """The shaft, ONE closed solid: its sides, its foot, the crown round
    its flue at the top, the flue's sides down FLUE_DEEP and its floor."""
    outer, flue = _ring(outline(c)), _ring(_flue(c))
    zf = max(zt - FLUE_DEEP, zb + 0.05)
    up, dn = (0.0, 0.0, 1.0), (0.0, 0.0, -1.0)
    out = [_face(color, dn, [(x, y, zb) for x, y in outer]),
           _face(color, up, [(x, y, zt) for x, y in outer],
                 [[(x, y, zt) for x, y in flue]]),
           _face(color, up, [(x, y, zf) for x, y in flue])]
    for ring, zlo, sign in ((outer, zb, 1.0), (flue, zf, -1.0)):
        for p, q in zip(ring, ring[1:] + ring[:1]):
            e = (q[0] - p[0], q[1] - p[1])
            want = (sign * e[1], -sign * e[0], 0.0)    # CCW: e × up = out
            out.append(_face(color, want, [(p[0], p[1], zlo),
                                           (q[0], q[1], zlo),
                                           (q[0], q[1], zt),
                                           (p[0], p[1], zt)]))
    return out


def _cap(c, zt) -> list:
    from shapely.geometry import Polygon
    from . import roofcut as RC
    cap = c.get("cap", "slab")
    if cap == "none":
        return []
    F = _local(c)

    def G(s, h, t):                     # box_faces' (s, h, c) order
        return F(s, t, h)
    hw, hd = float(c["w"]) / 2, float(c["d"]) / 2
    out = []
    for s0, t0 in ((-hw, -hd), (hw - PIER, -hd), (hw - PIER, hd - PIER),
                   (-hw, hd - PIER)):
        out += RC.box_faces(G, s0, s0 + PIER, zt + EPS, zt + PIER_H,
                            t0, t0 + PIER, CAP_COLOR)
    z1 = zt + PIER_H + EPS
    W, D = hw + CAP_OV, hd + CAP_OV
    if cap == "slab":
        return out + RC.box_faces(G, -W, W, z1, z1 + CAP_T, -D, D, CAP_COLOR)
    # a HOOD: a little gable along its depth, its two slopes across

    def H(a, b, h):                     # (across, up) section, along −t
        return F(a, -h, z1 + b)         # (right-handed: prism's sides out)
    rise = W * math.tan(math.radians(HOOD))
    return out + RC.prism(H, Polygon([(-W, 0.0), (W, 0.0), (0.0, rise)]),
                          -D, D, CAP_COLOR)


def _cone(c, zt) -> list:
    """A metal flue's cone cap on three legs."""
    from . import roofcut as RC
    r = float(c["w"]) / 2
    out = []
    for i in range(3):
        a = 2 * math.pi * i / 3
        mx, my = (float(c["x"]) + (r - 0.008) * math.cos(a),
                  float(c["y"]) + (r - 0.008) * math.sin(a))

        def G(s, h, t, mx=mx, my=my):
            return (mx + s, my + t, h)
        out += RC.box_faces(G, -0.005, 0.005, zt + EPS, zt + 0.12,
                            -0.005, 0.005, CAP_COLOR)
    zc = zt + 0.12 + EPS
    R = max(r * 2.0, r + 0.08)
    ring = [(float(c["x"]) + R * math.cos(2 * math.pi * i / SEGS),
             float(c["y"]) + R * math.sin(2 * math.pi * i / SEGS))
            for i in range(SEGS)]
    apex = (float(c["x"]), float(c["y"]), zc + R * 0.5)
    out.append(_face(CAP_COLOR, (0.0, 0.0, -1.0),
                     [(x, y, zc) for x, y in ring]))
    for p, q in zip(ring, ring[1:] + ring[:1]):
        mx, my = (p[0] + q[0]) / 2 - c["x"], (p[1] + q[1]) / 2 - c["y"]
        out.append(_face(CAP_COLOR, (mx, my, R * 0.5),
                         [(p[0], p[1], zc), (q[0], q[1], zc), apex]))
    return out


def _flashing(c, planes) -> list:
    """Round it on the roof — only where ONE slope is under it (a saddle
    on a ridge is the roofer's)."""
    from . import roofcut as RC
    got = _over(planes, outline(c, FLASH))
    if len(got) != 1:
        return []
    pl = got[0][0]
    ring = outline(c, FLASH).difference(outline(c, EPS))
    return RC.draped(lambda a, b, h: (a, b, h), ring,
                     lambda x, y: _top(pl, x, y), EPS, FLASH_H, CAP_COLOR)


def faces(c, planes, base: float, z0=None) -> list:
    """One chimney's faces (the roof cut round it apart — roofcut)."""
    zb, zt = span(c, planes, base, z0)
    out = _shaft(c, zb, zt, CAP_COLOR if c.get("k") == "metal"
                 else MASONRY_COLOR)
    out += _cone(c, zt) if c.get("k") == "metal" else _cap(c, zt)
    return out + _flashing(c, planes)


def hole(c):
    """What it cuts out of its roof: itself, 1 mm round (nothing
    coplanar)."""
    return outline(c, EPS) if c.get("k") == "metal" else \
        outline(c).buffer(EPS, join_style=2)


# ── at the click ──────────────────────────────────────────────────────────

def placed(planes, x: float, y: float, opts: dict) -> tuple:
    """(a chimney at (x, y) as the bar says, its width along the slope's
    eaves — None) or (None, why)."""
    from . import roofcut as RC
    pl = RC.plane_at(planes, x, y)
    if pl is None:
        return None, "Click on a slope of a roof"
    e1, _e2, _n = pl.axes()
    a = math.degrees(math.atan2(e1[1], e1[0])) if pl.angle > 0.05 else 0.0
    c = clean_one(dict(DEFAULTS, **{k: v for k, v in opts.items()
                                    if k in ("k", "w", "d", "cap")},
                       x=x, y=y, a=a))
    return c, None


def why(r: dict, faces_, planes, c: dict) -> str | None:
    """Why chimney ``c`` cannot go in roof ``r`` (built as ``faces_``) —
    None: it can."""
    from . import roofcut as RC
    if r.get("kind") == "tower":        # (rooftower: nothing cut in it)
        from .rooftower import WHY as _TOWER_WHY
        return _TOWER_WHY
    if r.get("cover") == "glass":
        return WHY_GLASS
    if RC.plane_at(planes, c["x"], c["y"]) is None:
        return "Click on a slope of a roof"
    mine = outline(c, 0.05)
    for o in r.get("chim") or []:
        if o is not c and outline(o).intersects(mine):
            return WHY_NEAR
    for w in r.get("rwin") or []:
        pl = RC.plane_at(planes, w["x"], w["y"])
        if pl is None:
            continue
        o3, e1, e2, _n = RC.window_frame(pl)
        from shapely.geometry import Polygon
        rect = RC.window_rect(pl, w)
        plan = Polygon([(o3[0] + a * e1[0] + b * e2[0],
                         o3[1] + a * e1[1] + b * e2[1])
                        for a, b in list(rect.exterior.coords)[:-1]])
        if plan.intersects(mine):
            return WHY_NEAR
    if r.get("dorm"):                   # its dormers (R5 lot 3)
        from . import roofdormer as DM
        for d in r["dorm"]:
            fr = DM.frame(d, planes)
            if fr is not None and DM.outline(fr).intersects(mine):
                return WHY_NEAR
    if RC._trussed(r) and RC._hits(faces_, hole(c), RC.PLAN, None,
                                   RC._rafter_color()):
        return RC.TRUSS_WHY
    return None


def label(c) -> str:
    if c.get("k") == "metal":
        return f"⌀{round(float(c['w']) * 100)}"
    return f"{round(float(c['w']) * 100)} × {round(float(c['d']) * 100)}"


def heights(doc: dict, r: dict, li: dict) -> list:
    """[(chimney, its height as built)] of roof ``r`` (its level ``li``:
    levels_info's) — for the quantities."""
    from . import roofplanes as RP
    from . import structure as S
    if not r.get("chim") or r.get("cover") == "glass":
        return []
    wall_t = max((float(w["t"]) for w in doc.get("walls") or []
                  if w.get("level") == r.get("level")), default=0.20)
    base = S.roof_base(r, li)
    try:
        planes = RP.roof_planes(r, base, wall_t)
    except Exception:  # noqa: BLE001 — its slopes unread: none counted
        return []
    out = []
    for c in r["chim"]:
        zb, zt = span(c, planes, base, li.get("z0"))
        out.append((c, zt - zb))
    return out
