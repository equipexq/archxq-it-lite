# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A PROFILE ROOF — «a wall lying down» (PLANO_TELHADOS_2.md, R3 —
06/12/2026; his ask of 05/12: the roof grows to its sides as a wall does,
in length and in width, with grips at its junctions to drag its shape).

The roof is its SECTION across, swept along its length: a list of
junctions (``prof``: [across, up]) — each stretch between two is a slope
(a ridge, a valley, a step, an upright glass face: anything) — repeated
``rep`` times across its width (a sawtooth, the school's bays, a shed of
many spans). Each slope of a bay has its own covering (``pcov``: solid,
glass, opaque panels — the school: a big slope solid, a small one glass);
its two end walls (``pend``) are wall, glass or open.

The record (``model``) keeps, beside every roof's (corners — a rectangle,
t, overhang, go, zmode, zh…):
    kind  "profile"
    prof  [[f, z], …] — f across ONE bay, 0 … 1 (never back: an upright
          stretch has two equal f), z its underside over the walls' top (m)
    rep   bays across the width (1 …)
    pcov  [cover of each slope of a bay] — "solid" | "glass" | "panel"
          (none: all solid)
    pend  "glass" | "open" — its end walls (none: wall)
    pbend [rise of each slope of a bay, a fraction of its chord] — an
          arc (+: bulging up / out, its left; 0.5: a half circle; −: in) —
          a vault, a segmental arch (R3 lot 2); none: all straight
    pax   the way it runs, degrees (world): x along, the section across
          its left — fixed once made, so the roof never turns when its
          sides are moved (none yet: along its long side)
Widths are fractions of a bay, heights metres: a roof made wider keeps
its heights, its slopes follow (a wall's length does the same).

Pure geometry, in the Lite too (it builds a Pro file's roofs)."""
from __future__ import annotations

import math

KIND = "profile"
COVERS = ("solid", "glass", "panel", "metal")   # (metal: R3 lot 4)
ENDS = ("wall", "glass", "open")
MAX_PTS = 24             # junctions in a bay
MAX_REP = 20             # bays
Z_MAX = 30.0             # m over the walls' top
MITRE = 4.0              # a mitre longer than this many thicknesses: bevelled
GAP = 0.001              # m — nothing coplanar
BEND_MAX = 0.5           # an arc's rise / its chord: a half circle at most
ARC_STEP = math.pi / 24  # an arc in facets of 7.5° (a half circle: 24)
STEEP = 0.5              # an end slope steeper than 60°: no overhang

#: a plain one (the «Profile» card on its own): a gable's section
DEFAULT = [[0.0, 0.0], [0.5, 1.5], [1.0, 0.0]]
#: the ready ones (library cards): (prof, rep, pcov)
PRESETS = {
    # the school (his photo, 05/12): two slopes of their own in each bay,
    # a long one solid, a short one glass
    "bays": ([[0.0, 0.0], [0.7, 1.8], [1.0, 0.0]], 2, ["solid", "glass"]),
    # a sawtooth: a slope up, then an upright glass face down
    "saw": ([[0.0, 0.0], [1.0, 1.6], [1.0, 0.0]], 4, ["solid", "glass"]),
    # a monitor: a lantern along the ridge, its sides glass
    "monitor": ([[0.0, 0.0], [0.4, 1.2], [0.4, 2.0], [0.6, 2.0],
                 [0.6, 1.2], [1.0, 0.0]], 1,
                ["solid", "glass", "solid", "glass", "solid"]),
    # butterflies side by side: valleys between high eaves
    "bfly": ([[0.0, 1.0], [0.5, 0.0], [1.0, 1.0]], 3, ["solid", "solid"]),
}
#: the curved ones (R3 lot 2): (prof, rep, pcov, pbend)
CURVED = {
    # a barrel vault: one half circle springing from the walls
    "vault": ([[0.0, 0.0], [1.0, 0.0]], 1, ["solid"], [0.5]),
    # a segmental arch: a flat one, its rise an eighth of its span
    "segment": ([[0.0, 0.0], [1.0, 0.0]], 1, ["solid"], [0.125]),
    # a curved sawtooth: each tooth's slope an arc, its glass upright
    "csaw": ([[0.0, 0.0], [1.0, 1.6], [1.0, 0.0]], 4, ["solid", "glass"],
             [0.12, 0.0]),
}


# ── the record ───────────────────────────────────────────────────────────
def _pts(raw) -> list:
    pts = []
    for p in raw or []:
        try:
            f = min(max(float(p[0]), 0.0), 1.0)
            z = min(max(float(p[1]), 0.0), Z_MAX)
        except (TypeError, ValueError, IndexError):
            continue
        if pts and f < pts[-1][0]:
            f = pts[-1][0]                       # never back
        q = [round(f, 4), round(z, 4)]
        if pts and q == pts[-1]:
            continue
        pts.append(q)
    if len(pts) < 2:
        return [list(p) for p in DEFAULT]
    if len(pts) > MAX_PTS:
        pts = pts[:MAX_PTS - 1] + [pts[-1]]
    pts[0][0], pts[-1][0] = 0.0, 1.0
    out = []
    for q in pts:                                # (forced ends: no twins)
        if not out or q != out[-1]:
            out.append(q)
    return out if len(out) >= 2 else [list(p) for p in DEFAULT]


def clean(e: dict) -> dict:
    """The profile keys of a roof as stored ({} for another kind)."""
    if (e or {}).get("kind") != KIND:
        return {}
    pts = _pts(e.get("prof"))
    n = len(pts) - 1
    raw = list(e.get("pcov") or [])
    cov = [c if c in COVERS else "solid" for c in raw[:n]]
    cov += ["solid"] * (n - len(cov))
    try:
        rep = int(min(max(round(float(e.get("rep", 1))), 1), MAX_REP))
    except (TypeError, ValueError):
        rep = 1
    out = {"prof": pts, "rep": rep}
    if any(c != "solid" for c in cov):
        out["pcov"] = cov
    if e.get("pend") in ("glass", "open"):
        out["pend"] = e["pend"]
    bend = []
    for k in list(e.get("pbend") or [])[:n]:
        try:
            bend.append(round(min(max(float(k), -BEND_MAX), BEND_MAX), 4))
        except (TypeError, ValueError):
            bend.append(0.0)
    bend += [0.0] * (n - len(bend))
    for i, k in enumerate(bend):
        if pts[i][0] == pts[i + 1][0]:
            bend[i] = 0.0                    # (an upright stretch: straight)
    if any(abs(k) > 1e-4 for k in bend):
        out["pbend"] = bend
    if e.get("corners") and len(e["corners"]) == 4:
        out["pax"] = _snap_pax(e)
    return out


def uses_glass(r: dict) -> bool:
    """A slope glass or panels, or its ends glass: the glass settings
    (``roofglass``) are kept with it."""
    return any(c in ("glass", "panel") for c in r.get("pcov") or []) \
        or r.get("pend") == "glass"


def default_pax(r: dict, kind: str | None = None) -> float:
    """The way a roof of this outline runs (degrees): along its long
    side — a gable's ridge, a shed's fall (``kind``: the kind it was)."""
    from .structure import rect_frame
    (_c, u0, ha, v0, hb) = rect_frame(r["corners"])
    along = ha >= hb
    k = kind or r.get("kind")
    if k in ("gable",) and r.get("ridge", "long") == "short":
        along = not along
    ux = u0 if along else v0
    if k in ("shed", "hidden") and r.get("fall") == "left":
        ux = (-ux[0], -ux[1])
    return round(math.degrees(math.atan2(ux[1], ux[0])), 4)


def _snap_pax(r: dict) -> float:
    """Its ``pax`` onto a side of its rectangle (the nearest of the four
    ways)."""
    from .structure import rect_frame
    want = r.get("pax")
    if want is None:
        return default_pax(r)
    (_c, u0, _ha, _v0, _hb) = rect_frame(r["corners"])
    a0 = math.degrees(math.atan2(u0[1], u0[0]))
    best = min((a0 + 90.0 * k for k in range(-4, 5)),
               key=lambda a: abs(((float(want) - a + 180.0) % 360.0) - 180.0))
    return round(((best + 180.0) % 360.0) - 180.0, 4)


def frame(r: dict):
    """(P, (cx, cy), ux, uy, A, B): x along it, y across (the section's
    0 … 1 from −B to +B), z up; A / B half its length / width."""
    cs = [tuple(p) for p in r["corners"]]
    ang = math.radians(float(r.get("pax", default_pax(r))))
    ux = (math.cos(ang), math.sin(ang))
    uy = (-ux[1], ux[0])
    mx = sum(p[0] for p in cs) / len(cs)
    my = sum(p[1] for p in cs) / len(cs)
    xs = [(p[0] - mx) * ux[0] + (p[1] - my) * ux[1] for p in cs]
    ys = [(p[0] - mx) * uy[0] + (p[1] - my) * uy[1] for p in cs]
    ox, oy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    cx = mx + ux[0] * ox + uy[0] * oy
    cy = my + ux[1] * ox + uy[1] * oy
    A, B = (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2

    def P(x, y, z):
        return (cx + ux[0] * x + uy[0] * y, cy + ux[1] * x + uy[1] * y, z)
    return P, (cx, cy), ux, uy, A, B


# ── its section ──────────────────────────────────────────────────────────
def layout(r: dict, B: float):
    """(points, segments): the underside's junctions across the whole
    width, (y, z over the walls' top), bays side by side; each segment
    (i, j, cover, bay, slope of the bay — None: the seam between two
    bays at different heights)."""
    prof = r.get("prof") or DEFAULT
    rep = max(1, int(r.get("rep", 1)))
    cov = list(r.get("pcov") or [])
    bend = list(r.get("pbend") or [])
    w = 2.0 * B / rep
    pts, segs = [], []
    for b in range(rep):
        for i, (f, z) in enumerate(prof):
            q = (-B + (b + float(f)) * w, float(z))
            if pts and abs(q[0] - pts[-1][0]) < 1e-9 \
                    and abs(q[1] - pts[-1][1]) < 1e-9:
                continue
            if pts:
                if i == 0:
                    segs.append((len(pts) - 1, len(pts), "solid", b, None))
                else:
                    c = cov[i - 1] if i - 1 < len(cov) else "solid"
                    c = c if c in COVERS else "solid"
                    k = float(bend[i - 1]) if i - 1 < len(bend) else 0.0
                    # a curved slope: its arc in facets, each one the slope
                    for m in (arc(pts[-1], q, k) if abs(k) > 1e-6 else ()):
                        segs.append((len(pts) - 1, len(pts), c, b, i - 1))
                        pts.append(m)
                    segs.append((len(pts) - 1, len(pts), c, b, i - 1))
            pts.append(q)
    return pts, segs


def arc_point(a, b, k: float, t: float):
    """The point ``t`` (0 … 1, by its angle) along the arc from ``a`` to
    ``b`` (y, z) rising ``k`` × its chord to its left."""
    (d, C) = _dir(a, b)
    h = k * C
    if abs(h) < 1e-9 or C < 1e-9:
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    n = _normal(d)
    th = 4.0 * math.atan(2.0 * h / C)            # its angle, signed
    R = C / (2.0 * math.sin(abs(th) / 2.0))
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    off = h - math.copysign(R, h)
    c = (m[0] + n[0] * off, m[1] + n[1] * off)
    v = (a[0] - c[0], a[1] - c[1])
    ph = -th * t
    cs, sn = math.cos(ph), math.sin(ph)
    return (c[0] + v[0] * cs - v[1] * sn, c[1] + v[0] * sn + v[1] * cs)


def arc(a, b, k: float) -> list:
    """The arc's inner points (not ``a``, not ``b``), facets of 7.5° —
    an arc going back across, or under the walls' top, made flatter
    until it does not (none: it stays straight)."""
    for _try in range(24):
        if abs(k) < 1e-4:
            return []
        th = abs(4.0 * math.atan(2.0 * k))
        n = max(2, int(math.ceil(th / ARC_STEP)))
        got = [arc_point(a, b, k, j / n) for j in range(1, n)]
        ys = [a[0]] + [p[0] for p in got] + [b[0]]
        if all(ys[j + 1] >= ys[j] - 1e-9 for j in range(len(ys) - 1)) \
                and all(p[1] >= -1e-9 for p in got):
            return got
        k *= 0.8
    return []


def angles(r: dict) -> list:
    """Each slope's pitch, degrees (its first bay; an upright one 90)."""
    if not r.get("corners"):
        return []
    _P, _c, _ux, _uy, _A, B = frame(r)
    pts, segs = layout(dict(r, rep=1), B / max(1, int(r.get("rep", 1))))
    out = []
    for i, j, _c2, _b, s in segs:
        dy, dz = pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]
        if s is not None:
            out.append(math.degrees(math.atan2(abs(dz), abs(dy))))
    return out


def _extended(pts, o: float):
    """The points with the overhang: the first and the last slope carried
    on ``o`` past the walls' line (an upright one: not)."""
    out = list(pts)
    if o <= 1e-9 or len(pts) < 2:
        return out
    (y0, z0), (y1, z1) = pts[0], pts[1]
    if y1 - y0 > STEEP * math.hypot(y1 - y0, z1 - z0):
        out[0] = (y0 - o, z0 - o * (z1 - z0) / (y1 - y0))
    (ya, za), (yb, zb) = pts[-2], pts[-1]
    if yb - ya > STEEP * math.hypot(yb - ya, zb - za):
        out[-1] = (yb + o, zb + o * (zb - za) / (yb - ya))
    return out


def _dir(a, b):
    dy, dz = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dy, dz)
    return (dy / L, dz / L), L


def _normal(d):
    return (-d[1], d[0])                    # its left: out, up


def _meet(p, d, q, e):
    """Where the line p + s·d meets q + t·e (None: parallel)."""
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-12:
        return None
    s = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * s, p[1] + d[1] * s)


def _turn(d0, d1) -> float:
    """The turn from d0 to d1, radians: + to the left (a valley on top),
    − to the right (a ridge)."""
    return math.atan2(d0[0] * d1[1] - d0[1] * d1[0],
                      d0[0] * d1[0] + d0[1] * d1[1])


def tops(U, t: float):
    """For every junction of the underside ``U`` the top's point(s): its
    ends plumb (an eave's fascia upright), every junction mitred — or, a
    mitre too long, two points (bevelled). [[(y, z), …]] one list a
    junction."""
    k = len(U)
    ds = [_dir(U[i], U[i + 1])[0] for i in range(k - 1)]
    out = []
    for j in range(k):
        if j == 0 or j == k - 1:
            d = ds[0] if j == 0 else ds[-1]
            n = _normal(d)
            p = (U[j][0] + n[0] * t, U[j][1] + n[1] * t)
            # plumb: along it to the upright — not on a slope steeper than
            # 60° (a vault's springing, 86°: plumb, its fascia shot 3 m up
            # out of the arc — video 42, 12/12/2026); square there, as it
            # has no overhang either (_extended, STEEP)
            if abs(d[0]) > STEEP:
                s = (U[j][0] - p[0]) / d[0]
                p = (U[j][0], p[1] + d[1] * s)
            out.append([p])
            continue
        d0, d1 = ds[j - 1], ds[j]
        n0, n1 = _normal(d0), _normal(d1)
        a = (U[j][0] + n0[0] * t, U[j][1] + n0[1] * t)
        b = (U[j][0] + n1[0] * t, U[j][1] + n1[1] * t)
        m = _meet(a, d0, b, d1)
        if m is None:
            out.append([a])
        elif math.dist(m, U[j]) > MITRE * t:
            out.append([a, b])
        else:
            out.append([m])
    return out


def section_of(U, T, i0: int, i1: int):
    """The solid section of the slopes i0 … i1 − 1 (points i0 … i1): its
    underside, its top back — counter-clockwise in (y, z). A run's end at
    a junction (not the roof's edge) on its mitre."""
    bottom = [U[i] for i in range(i0, i1 + 1)]
    top = []
    for j in range(i0, i1 + 1):
        pts = T[j]
        if len(pts) == 2 and j == i0:
            pts = [pts[1]]                   # (its own slope's side)
        elif len(pts) == 2 and j == i1:
            pts = [pts[0]]
        top += pts
    return bottom + list(reversed(top))


# ── its faces ────────────────────────────────────────────────────────────
def faces(r: dict, base: float, wall_t: float = 0.20) -> list:
    """The profile roof's faces: its solid slopes swept along it, its glass
    ones glazed, its end walls (wall, glass, open) and the eave walls
    filled up to it — 2 mm under it, 1 mm off the walls' faces."""
    from . import structure as S
    P, _c, ux, uy, A, B = frame(r)
    if A < 0.05 or B < 0.05:
        return []
    t = float(r.get("t", 0.20))
    o = float(r.get("overhang", 0.0))
    go = float(r.get("go", o))
    X = A + go
    pts, segs = layout(r, B)
    if len(pts) < 2:
        return []
    U = [(y, base + z) for y, z in _extended(pts, o)]
    T = tops(U, t)
    out = []
    g = None
    if uses_glass(r):
        from . import roofglass as RG
        g = RG.settings(r)
        g["_pat"] = None
    # the solid slopes: in runs, each swept once — tiles and METAL SHEETS
    # (R3 lot 4) runs of their own, the sheets in their colour
    run = rk = None
    for k, (i, j, cov, _b, _s) in enumerate(segs + [(None,) * 5]):
        kind = None if cov is None else "metal" if cov == "metal" else \
            "solid" if (cov == "solid" or g is None) else None
        if run is not None and kind != rk:
            end = segs[k - 1][1]
            sec = section_of(U, T, run, end)
            got = []
            if _valid(sec):
                got = _swept(sec, end - run + 1, X, P)
            else:                            # (never: each slope alone)
                for a in range(run, end):
                    got += _swept(section_of(U, T, a, a + 1), 2, X, P)
            if rk == "metal":
                for f in got:
                    if f["color"] == S.ROOF_COLOR:
                        f["color"] = S.METAL_COLOR
            out += got
            run = None
        if kind is not None and run is None:
            run, rk = i, kind
    # the glass ones
    if g is not None:
        for k, (i, j, cov, _b, _s) in enumerate(segs):
            if cov in ("solid", "metal"):
                continue
            out += _glazed(U, segs, k, X, P, ux, uy, g, cov == "panel")
    out += _ends(r, U, pts, B, A, base, wall_t, P, g)
    out += _eave_fills(pts, U, A, B, base, wall_t, P)
    return out


def _swept(sec, nb: int, X: float, P) -> list:
    """A run's section swept along it — every face but its UNDERSIDE (the
    first ``nb`` points' edges) marked «not a slope» (``_nos``): its
    ends, its top, a mitred end over a glass face are never read back as
    slopes (roofplanes)."""
    from . import structure as S
    got = S._sweep(sec, -X, X, P, S.ROOF_COLOR)
    for k, f in enumerate(got):
        if k < 2 or k - 2 >= nb - 1:
            f["_nos"] = True
    return got


def valleys(r: dict) -> list:
    """[(y across, z over the walls' top)] of its VALLEYS — the junctions
    both slopes rise away from (a sawtooth's glass foot, a butterfly's
    middle, the seam of two bays): where its water gathers."""
    _P, _c, _ux, _uy, _A, B = frame(r)
    pts, _segs = layout(r, B)
    out = []
    for j in range(1, len(pts) - 1):
        (ya, za), (y, z), (yb, zb) = pts[j - 1], pts[j], pts[j + 1]
        if za > z + 1e-6 and zb > z + 1e-6:
            out.append((y, z))
    return out


def _valid(sec) -> bool:
    try:
        from shapely.geometry import Polygon
        pg = Polygon(sec)
        return pg.is_valid and pg.area > 1e-8
    except Exception:  # noqa: BLE001
        return False


def _glazed(U, segs, k, X, P, ux, uy, g, opaque) -> list:
    """Slope ``k`` glazed (or its panels): the bars from its underside
    out, as deep as the glass roof's (``gd``); kept off the slopes next to
    it — a valley's wedge, 1 mm."""
    from shapely.geometry import box
    from . import roofglass as RG
    i, j = segs[k][0], segs[k][1]
    a = U[i]
    d, L = _dir(U[i], U[j])
    n = _normal(d)
    gd = float(g["gd"])

    def trim(at_start: bool) -> float:
        nb = k - 1 if at_start else k + 1
        if nb < 0 or nb >= len(segs):
            return 0.0
        e, _l = _dir(U[segs[nb][0]], U[segs[nb][1]])
        turn = _turn(e, d) if at_start else _turn(d, e)
        if turn > 1e-6:                      # a valley: off its wedge
            return gd * math.tan(min(turn, 2.6) / 2) + GAP
        return GAP
    z0, z1 = trim(True), L - trim(False)
    if z1 - z0 < 0.02:
        return []
    # an edge it shares with the glazed one next to it, over a ridge (the
    # facets of a curved slope): half a bar each, one bar there
    from shapely.geometry import LineString
    shared = []
    for at_start, zz in ((True, z0), (False, z1)):
        nb = k - 1 if at_start else k + 1
        if 0 <= nb < len(segs) and segs[nb][2] != "solid" \
                and segs[nb][4] is not None:
            e, _l = _dir(U[segs[nb][0]], U[segs[nb][1]])
            if (_turn(e, d) if at_start else _turn(d, e)) <= 1e-6:
                shared.append(LineString([(-X, zz), (X, zz)]))

    def Pl(s, c, z):
        return P(s, a[0] + d[0] * z + n[0] * c, a[1] + d[1] * z + n[1] * c)

    def out_dir(ds, dz, dc):
        vy = d[0] * dz + n[0] * dc
        vz = d[1] * dz + n[1] * dc
        return (ux[0] * ds + uy[0] * vy, ux[1] * ds + uy[1] * vy, vz)
    return RG.glaze(box(-X, z0, X, z1), Pl, out_dir,
                    dict(g, _shared=tuple(shared)), side_opaque=opaque)


def _under(U, base: float):
    """The region under the underside (2 mm under it) down past the walls'
    top — shapely, (y, z)."""
    from shapely.geometry import Polygon
    ring = [(y, z - 0.002) for y, z in U]
    ring += [(U[-1][0], base - 50.0), (U[0][0], base - 50.0)]
    try:
        return Polygon(ring).buffer(0)
    except Exception:  # noqa: BLE001
        return Polygon()


def _parts(geom) -> list:
    from shapely.geometry.polygon import orient
    out = []
    for p in getattr(geom, "geoms", [geom]):
        if p.is_empty or p.geom_type != "Polygon" or p.area < 1e-5:
            continue
        out.append(list(orient(p, 1.0).exterior.coords)[:-1])
    return out


def _ends(r, U, pts, B, A, base, wall_t, P, g) -> list:
    """The two END walls up to it (its section, under its underside):
    wall, glass with the glass roof's grid, or open (``pend``)."""
    from shapely.geometry import box
    from . import structure as S
    end = r.get("pend", "wall")
    if end == "open":
        return []
    reg = _under(U, base).intersection(
        box(-B + 0.001, base - 0.001, B - 0.001, base + Z_MAX + 50.0))
    out = []
    for poly in _parts(reg):
        if end == "glass" and g is not None:
            from . import roofglass as RG
            out += RG.end_faces(poly, A - wall_t / 2, P, g, wall_t)
            out += RG.end_faces(poly, -A + wall_t / 2, P, g, wall_t)
        else:
            got = S._sweep(poly, A - wall_t + 0.001, A - 0.001, P,
                           S.GABLE_COLOR)
            got += S._sweep(poly, -A + 0.001, -A + wall_t - 0.001, P,
                            S.GABLE_COLOR)
            # (asked for — «End walls: Wall»: kept at its own height too,
            # where the roof's other wall fills go; #133, 14/12/2026 — they
            # went, and «Wall» looked as «Open»)
            for f in got:
                f["_end"] = True
            out += got
    return out


def _eave_fills(pts, U, A, B, base, wall_t, P) -> list:
    """The EAVE walls (along it, at its two sides) filled up to its
    underside — a wedge under a slope, a high wall under a high edge; an
    upright face on the walls' line (a sawtooth's last glass): up to its
    foot only."""
    from shapely.geometry import box
    from . import structure as S
    out = []
    under = _under(U, base)
    for side in (-1, +1):
        yo = side * (B - 0.001)
        yi = side * (B - wall_t + 0.001)
        edge = [z for y, z in pts if abs(y - side * B) < 1e-6]
        cap = base + min(edge) - 0.002 if len(edge) > 1 else \
            base + Z_MAX + 50.0
        if cap <= base + 0.002:
            continue
        reg = under.intersection(box(min(yo, yi), base - 0.001,
                                     max(yo, yi), cap))
        for poly in _parts(reg):
            out += S._sweep(poly, -A + wall_t, A - wall_t, P, S.GABLE_COLOR)
    return out


# ── its quantities ───────────────────────────────────────────────────────
def count(r: dict, base: float, wall_t: float = 0.20) -> dict:
    """{"area" (m², along every slope, the eaves too), "glass", "panel"
    (m²), "bars_m"} — as roofglass.count gives a glass roof's."""
    from shapely.geometry import box
    from . import roofglass as RG
    _P, _c, _ux, _uy, A, B = frame(r)
    o = float(r.get("overhang", 0.0))
    X = A + float(r.get("go", o))
    pts, segs = layout(r, B)
    U = _extended(pts, o)
    got = {"area": 0.0, "glass": 0.0, "panel": 0.0, "bars_m": 0.0}
    g = None
    if uses_glass(r):
        g = RG.settings(r)
        g["_pat"] = None
    bw = max(float(g["gw"]), 1e-3) if g else 1.0
    for i, j, cov, _b, _s in segs:
        _d, L = _dir(U[i], U[j])
        got["area"] += 2 * X * L
        if cov == "solid" or g is None:
            continue
        bars, panes, _rows = RG._grid(box(-X, 0.0, X, L), dict(g,
                                                               _shared=()))
        got["bars_m"] += bars.area / bw
        a = sum(p.area for p in getattr(panes, "geoms", [panes])
                if not p.is_empty and p.geom_type == "Polygon")
        got["panel" if cov == "panel" else "glass"] += a
    return {k: round(v, 3) for k, v in got.items()}


# ── what changes it ──────────────────────────────────────────────────────
def from_roof(r: dict) -> dict:
    """A gable, a shed, a butterfly (any rectangle roof) as a profile roof
    — the same section, nothing lost: {kind, pax, prof, rep, pcov, pend}
    to put on it. Another kind: a gable's section at its slope."""
    from . import structure as S
    k = r.get("kind")
    out = {"kind": KIND, "rep": 1, "pax": default_pax(r, k)}
    work = dict(r, pax=out["pax"])
    _P, _c, _ux, _uy, _A, B = frame(work)
    tan = math.tan(math.radians(float(r.get("slope", 30.0))))
    if k == "gable":
        t1, _t2, ym = S.gable_ridge(r, B)
        h1, h2 = S.gable_eaves(r, B)
        f = (ym + B) / (2 * B) if B > 1e-9 else 0.5
        prof = [[0.0, h1], [f, h1 + (B + ym) * t1], [1.0, h2]]
    elif k == "shed":
        prof = [[0.0, 0.0], [1.0, 2 * B * tan]]
    elif k == "butterfly":
        prof = [[0.0, B * tan], [0.5, 0.0], [1.0, B * tan]]
    elif k == "flat":
        prof = [[0.0, 0.0], [1.0, 0.0]]
    else:
        prof = [[0.0, 0.0], [0.5, B * tan], [1.0, 0.0]]
    out["prof"] = _pts(prof)
    n = len(out["prof"]) - 1
    if r.get("cover") == "metal":            # its sheets (R3 lot 4)
        out["pcov"] = ["metal"] * n
    if r.get("cover") == "glass":
        gon = r.get("gon", "all")
        if n == 2 and gon == "a":
            out["pcov"] = ["glass", "panel"]
        elif n == 2 and gon == "b":
            out["pcov"] = ["panel", "glass"]
        else:
            out["pcov"] = ["glass"] * n
        if r.get("gend") in ("glass", "open"):
            out["pend"] = r["gend"]
    return out


def preset(key: str) -> dict:
    prof, rep, cov = PRESETS[key]
    # (what it does not set, cleared: a straight one on a curved roof, an
    # all-solid one on a glass one — never the last one's left over)
    return {"kind": KIND, "prof": [list(p) for p in prof], "rep": rep,
            "pcov": list(cov) if any(c != "solid" for c in cov) else None,
            "pbend": None}


def junction_moved(r: dict, i: int, dy: float, dz: float):
    """(the record with junction ``i`` of its bays moved ``dy`` across,
    ``dz`` up, why not). An edge junction (the first, the last) of a
    one-bay roof dragged across moves that SIDE (its other junctions stay
    where they are); of more bays, only up / down."""
    prof = [list(p) for p in r.get("prof") or DEFAULT]
    if not 0 <= i < len(prof):
        return r, "Gone"
    rep = max(1, int(r.get("rep", 1)))
    _P, _c, _ux, uy, _A, B = frame(r)
    w = 2.0 * B / rep
    f, z = prof[i]
    z2 = round(min(max(z + dz, 0.0), Z_MAX), 4)
    edge = i in (0, len(prof) - 1)
    new = dict(r)
    if edge and rep == 1 and abs(dy) > 1e-9:
        got, why = side_moved(r, -1 if i == 0 else +1, dy)
        if why:
            return r, why
        new = got
        prof = [list(p) for p in new["prof"]]
    elif not edge:
        lo, hi = prof[i - 1][0], prof[i + 1][0]
        f = min(max(f + dy / w, lo), hi)
    prof[i] = [round(prof[i][0] if edge else f, 4), z2]
    new["prof"] = _pts(prof)
    if len(new["prof"]) != len(prof):
        # two junctions made one: its slope's covering (and arc) goes
        for key in ("pcov", "pbend"):
            got = list(r.get(key) or [])
            if got:
                del got[min(i, len(got) - 1)]
                new[key] = got
    return new, None


def side_moved(r: dict, side: int, d: float):
    """(the record with its −y (side −1) / +y (+1) side moved ``d`` across
    (+: to +y), why not): with one bay its junctions stay where they are
    (the stretch at the edge grows, as a wall's); with more, the bays
    share the new width."""
    P, (cx, cy), ux, uy, A, B = frame(r)
    if side < 0 and 2 * B - d < 0.5 or side > 0 and 2 * B + d < 0.5:
        return r, "Too narrow"
    cs = []
    for p in r["corners"]:
        yl = (p[0] - cx) * uy[0] + (p[1] - cy) * uy[1]
        if (yl < 0) == (side < 0):
            p = [round(p[0] + uy[0] * d, 4), round(p[1] + uy[1] * d, 4)]
        cs.append([float(p[0]), float(p[1])])
    new = dict(r, corners=cs, pax=r.get("pax", default_pax(r)))
    return keep_junctions(r, new), None


def keep_junctions(old: dict, new: dict) -> dict:
    """A one-bay roof whose sides moved: its junctions where they were
    (only the stretches at the edges grow or shrink)."""
    new = dict(new, pax=old.get("pax", default_pax(old)))
    if int(old.get("rep", 1)) != 1 or not old.get("prof"):
        return new
    _P, (cx, cy), _ux, uy, _A, B = frame(old)
    _P2, (nx, ny), _ux2, uy2, _A2, B2 = frame(dict(new, pax=old.get(
        "pax", default_pax(old))))
    if B2 < 1e-6:
        return new
    shift = (cx - nx) * uy2[0] + (cy - ny) * uy2[1]
    prof = []
    for k, (f, z) in enumerate(old["prof"]):
        y = -B + f * 2 * B + shift               # its place, the new frame
        f2 = 0.0 if k == 0 else 1.0 if k == len(old["prof"]) - 1 else \
            min(max((y + B2) / (2 * B2), 0.0), 1.0)
        prof.append([f2, z])
    return dict(new, prof=_pts(prof))


def split(r: dict, s: int, at: float) -> dict:
    """Slope ``s`` of its bays split at ``at`` (0 … 1 along it): a
    junction more, both halves its covering."""
    prof = [list(p) for p in r.get("prof") or DEFAULT]
    if not 0 <= s < len(prof) - 1 or len(prof) >= MAX_PTS:
        return r
    (f0, z0), (f1, z1) = prof[s], prof[s + 1]
    k = min(max(at, 0.05), 0.95)
    bend = list(r.get("pbend") or [])
    kb = float(bend[s]) if s < len(bend) else 0.0
    q = [round(f0 + (f1 - f0) * k, 4), round(z0 + (z1 - z0) * k, 4)]
    if abs(kb) > 1e-6 and r.get("corners"):
        # on its arc: two arcs, each its share of the angle
        _P, _c, _ux, _uy, _A, B = frame(r)
        w = 2.0 * B / max(1, int(r.get("rep", 1)))
        th = 4.0 * math.atan(2.0 * kb)
        y, z = arc_point((f0 * w, z0), (f1 * w, z1), kb, k)
        q = [round(min(max(y / w, f0), f1), 4), round(max(z, 0.0), 4)]
        bend[s:s + 1] = [round(math.tan(th * k / 4.0) / 2.0, 4),
                         round(math.tan(th * (1 - k) / 4.0) / 2.0, 4)]
    elif bend:
        bend.insert(s + 1, 0.0)
    prof.insert(s + 1, q)
    new = dict(r, prof=prof)
    if bend:
        new["pbend"] = bend
    cov = list(r.get("pcov") or [])
    if cov:
        cov.insert(s + 1, cov[s] if s < len(cov) else "solid")
        new["pcov"] = cov
    return new


def merge(r: dict, s: int) -> dict:
    """Slope ``s`` and the next one made one (the junction between them
    gone) — the first one's covering."""
    prof = [list(p) for p in r.get("prof") or DEFAULT]
    if not 0 <= s < len(prof) - 2:
        return r
    del prof[s + 1]
    new = dict(r, prof=prof)
    cov = list(r.get("pcov") or [])
    if len(cov) > s + 1:
        del cov[s + 1]
        new["pcov"] = cov
    bend = list(r.get("pbend") or [])
    if bend:                                 # (the one made: straight)
        bend[s:s + 2] = [0.0]
        bend = bend[:len(prof) - 1]
        if any(abs(float(b)) > 1e-4 for b in bend):
            new["pbend"] = bend
        else:
            new.pop("pbend", None)           # (none curved: nothing kept)
    return new


def bent(r: dict, s: int, k: float) -> dict:
    """Slope ``s`` of its bays an arc rising ``k`` × its chord (0:
    straight again)."""
    n = len(r.get("prof") or DEFAULT) - 1
    bend = list(r.get("pbend") or []) + [0.0] * n
    bend = bend[:n]
    if 0 <= s < n:
        bend[s] = round(min(max(float(k), -BEND_MAX), BEND_MAX), 4)
    new = dict(r, pbend=bend)
    if all(abs(b) < 1e-4 for b in bend):
        new.pop("pbend", None)
    return new


def curved(key: str) -> dict:
    """A curved ready one (the library's Barrel vault…)."""
    prof, rep, cov, bend = CURVED[key]
    return {"kind": KIND, "prof": [list(p) for p in prof], "rep": rep,
            "pbend": list(bend),
            "pcov": list(cov) if any(c != "solid" for c in cov) else None}


def covered(r: dict, s: int, cover: str) -> dict:
    """Slope ``s`` of its bays covered ``cover`` (solid / glass / panel)."""
    n = len(r.get("prof") or DEFAULT) - 1
    cov = list(r.get("pcov") or ["solid"] * n)
    cov += ["solid"] * (n - len(cov))
    if 0 <= s < n and cover in COVERS:
        cov[s] = cover
    new = dict(r, pcov=cov)
    if all(c == "solid" for c in cov):
        new.pop("pcov", None)
    return new


def mirrored(r: dict) -> dict:
    """The profile turned round (its other side first)."""
    return dict(r, pax=round(((float(r.get("pax", default_pax(r))) + 360.0)
                              % 360.0) - 180.0, 4))


# ── the Shape tab's edits (R3 lot 2 — roofprofiletab.py) ─────────────────
#: the refusals, said where the eye is
WHY_ARC = ("That arc would go under the walls' top, or back across — a "
           "smaller rise")
WHY_ROUND = "Round a corner between two straight slopes"
WHY_BIG = "Too big for these slopes — a smaller size"
WHY_FLAT = "No corner there: the two slopes run on straight"
WHY_MANY = "That many junctions is the most a bay takes"


def bay_width(r: dict) -> float:
    """One bay's width, metres."""
    _P, _c, _ux, _uy, _A, B = frame(r)
    return 2.0 * B / max(1, int(r.get("rep", 1)))


def why(r: dict) -> str | None:
    """None: its arcs can be built as they are — else why not."""
    w = bay_width(r)
    prof = r.get("prof") or DEFAULT
    bend = list(r.get("pbend") or [])
    if len(prof) > MAX_PTS:
        return WHY_MANY
    for i, k in enumerate(bend[:len(prof) - 1]):
        if abs(float(k)) > 1e-4:
            a = (float(prof[i][0]) * w, float(prof[i][1]))
            b = (float(prof[i + 1][0]) * w, float(prof[i + 1][1]))
            got = arc(a, b, float(k))
            first = (arc_point(a, b, float(k), 1.0 / (len(got) + 1))
                     if got else None)
            if not got or math.dist(got[0], first) > 1e-6:
                return WHY_ARC               # (made flatter: not as asked)
    return None


def moved_to(r: dict, i: int, y: float, z: float):
    """(record, why not) junction ``i`` put at (``y`` across its bay, ``z``
    up), metres — the edges up / down only (their side is the roof's)."""
    w = bay_width(r)
    prof = r.get("prof") or DEFAULT
    if not 0 <= i < len(prof):
        return r, "Gone"
    f0, z0 = float(prof[i][0]), float(prof[i][1])
    edge = i in (0, len(prof) - 1)
    return junction_moved(r, i, 0.0 if edge else y - f0 * w, z - z0)


def _corner(r: dict, i: int, size: float, rounded: bool):
    w = bay_width(r)
    prof = [list(map(float, p)) for p in r.get("prof") or DEFAULT]
    n = len(prof) - 1
    if not 0 < i < n:
        return r, "Pick a junction between two slopes"
    if len(prof) + 1 > MAX_PTS:
        return r, WHY_MANY
    bend = (list(r.get("pbend") or []) + [0.0] * n)[:n]
    if abs(bend[i - 1]) > 1e-4 or abs(bend[i]) > 1e-4:
        return r, WHY_ROUND
    A = (prof[i - 1][0] * w, prof[i - 1][1])
    J = (prof[i][0] * w, prof[i][1])
    Bq = (prof[i + 1][0] * w, prof[i + 1][1])
    (d0, L0), (d1, L1) = _dir(A, J), _dir(J, Bq)
    turn = _turn(d0, d1)
    if abs(turn) < 1e-3:
        return r, WHY_FLAT
    d = size * math.tan(abs(turn) / 2.0) if rounded else size
    if d <= 1e-4 or d > 0.95 * L0 or d > 0.95 * L1:
        return r, WHY_BIG
    p1 = (J[0] - d0[0] * d, J[1] - d0[1] * d)
    p2 = (J[0] + d1[0] * d, J[1] + d1[1] * d)
    k = 0.0
    if rounded:                       # a ridge bulges out, a valley in
        k = -math.copysign(math.tan(abs(turn) / 4.0) / 2.0, turn)
    new_prof = prof[:i] + [[round(p1[0] / w, 4), round(p1[1], 4)],
                           [round(p2[0] / w, 4), round(p2[1], 4)]] \
        + prof[i + 1:]
    new = dict(r, prof=new_prof)
    nb = bend[:i] + [round(k, 4)] + bend[i:]
    new["pbend"] = nb if any(abs(x) > 1e-4 for x in nb) else None
    cov = list(r.get("pcov") or [])
    if cov:
        cov = (cov + ["solid"] * n)[:n]
        new["pcov"] = cov[:i] + [cov[i - 1]] + cov[i:]
    w2 = why(new)
    return (r, w2) if w2 else (new, None)


def rounded(r: dict, i: int, radius: float):
    """(record, why not): junction ``i`` rounded — an arc of ``radius``
    tangent to both slopes."""
    return _corner(r, i, radius, True)


def chamfered(r: dict, i: int, size: float):
    """(record, why not): junction ``i`` cut off ``size`` along each
    slope."""
    return _corner(r, i, size, False)


def bent_to(r: dict, s: int, rise: float):
    """(record, why not): slope ``s`` an arc rising ``rise`` metres off
    its chord (+: out / up)."""
    w = bay_width(r)
    prof = r.get("prof") or DEFAULT
    if not 0 <= s < len(prof) - 1:
        return r, "Gone"
    a = (float(prof[s][0]) * w, float(prof[s][1]))
    b = (float(prof[s + 1][0]) * w, float(prof[s + 1][1]))
    C = math.dist(a, b)
    if abs(a[0] - b[0]) < 1e-9:
        return r, "An upright slope stays straight"
    k = rise / C if C > 1e-9 else 0.0
    if abs(k) > BEND_MAX + 1e-9:
        return r, "Half a circle is the most an arc rises"
    new = bent(r, s, k)
    w2 = why(new)
    return (r, w2) if w2 else (new, None)


def ready(key: str, w: float, z0: float = 0.0) -> dict:
    """A ready section on a bay ``w`` metres wide (the Shape tab):
    {prof, pbend, pcov} — vault, segmental arch, pointed arch, gable."""
    if key == "vault":
        return {"prof": [[0.0, z0], [1.0, z0]], "pbend": [0.5],
                "pcov": None}
    if key == "segment":
        return {"prof": [[0.0, z0], [1.0, z0]], "pbend": [0.125],
                "pcov": None}
    if key == "pointed":
        # two arcs, each the span's radius (an equilateral arch)
        h = w * math.sqrt(3.0) / 2.0
        return {"prof": [[0.0, z0], [0.5, round(z0 + h, 4)], [1.0, z0]],
                "pbend": [round(math.tan(math.radians(15)) / 2, 4)] * 2,
                "pcov": None}
    return {"prof": [[0.0, z0], [0.5, round(z0 + w / 2 * math.tan(
        math.radians(30)), 4)], [1.0, z0]], "pbend": None, "pcov": None}


def hit(r: dict, base: float, ray):
    """(slope of its bays, bay, how far along it 0 … 1, distance) where
    the ray (origin, direction) meets the roof's top first — None."""
    (ox, oy, oz), (dx, dy, dz) = ray
    P, (cx, cy), ux, uy, A, B = frame(r)
    t = float(r.get("t", 0.20))
    o = float(r.get("overhang", 0.0))
    X = A + float(r.get("go", o))
    pts, segs = layout(r, B)
    U = _extended(pts, o)
    # the ray in the roof's own frame
    lo = ((ox - cx) * ux[0] + (oy - cy) * ux[1],
          (ox - cx) * uy[0] + (oy - cy) * uy[1], oz - base)
    ld = (dx * ux[0] + dy * ux[1], dx * uy[0] + dy * uy[1], dz)
    # each facet's place along its slope (a curved one: many facets)
    run, tot = {}, {}
    for i, j, _cov, b, s in segs:
        _d, L = _dir(U[i], U[j])
        run[i] = tot.get((b, s), 0.0)
        tot[(b, s)] = run[i] + L
    best = None
    for i, j, _cov, b, s in segs:
        d, L = _dir(U[i], U[j])
        n = _normal(d)
        a = (U[i][0] + n[0] * t, U[i][1] + n[1] * t)
        den = ld[1] * n[0] + ld[2] * n[1]
        if abs(den) < 1e-12:
            continue
        k = ((a[0] - lo[1]) * n[0] + (a[1] - lo[2]) * n[1]) / den
        if k <= 0 or (best is not None and k >= best[3]):
            continue
        x = lo[0] + ld[0] * k
        y, z = lo[1] + ld[1] * k, lo[2] + ld[2] * k
        along = (y - a[0]) * d[0] + (z - a[1]) * d[1]
        if abs(x) <= X and -1e-6 <= along <= L + 1e-6 and s is not None:
            frac = (run[i] + min(max(along, 0.0), L)) / max(tot[(b, s)],
                                                             1e-9)
            best = (s, b, min(max(frac, 0.0), 1.0), k)
    return best


def bend_points(r: dict, base: float) -> list:
    """[(slope, world point, world normal, rise m)] — each slope's middle
    on its arc (straight: its chord's middle), first bay, its end at +x:
    where its bend grip stands (an upright one has none)."""
    P, _c, ux, uy, A, B = frame(r)
    o = float(r.get("overhang", 0.0))
    X = A + float(r.get("go", o))
    w = 2.0 * B / max(1, int(r.get("rep", 1)))
    prof = r.get("prof") or DEFAULT
    bend = list(r.get("pbend") or [])
    out = []
    for s in range(len(prof) - 1):
        a = (-B + float(prof[s][0]) * w, float(prof[s][1]))
        b = (-B + float(prof[s + 1][0]) * w, float(prof[s + 1][1]))
        if abs(a[0] - b[0]) < 1e-9:
            continue
        k = float(bend[s]) if s < len(bend) else 0.0
        d, C = _dir(a, b)
        n = _normal(d)
        m = arc_point(a, b, k, 0.5)
        out.append((s, P(X, m[0], base + m[1]),
                    (uy[0] * n[0], uy[1] * n[0], n[1]), k * C))
    return out


def junction_points(r: dict, base: float) -> list:
    """[(junction of its bays, world point)] — its first bay's, on its end
    at +x (its underside there): where the grips stand."""
    P, _c, _ux, _uy, A, B = frame(r)
    o = float(r.get("overhang", 0.0))
    X = A + float(r.get("go", o))
    rep = max(1, int(r.get("rep", 1)))
    w = 2.0 * B / rep
    return [(i, P(X, -B + float(f) * w, base + float(z)))
            for i, (f, z) in enumerate(r.get("prof") or DEFAULT)]
