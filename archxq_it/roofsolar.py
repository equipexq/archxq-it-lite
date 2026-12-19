# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""SOLAR PANELS on a roof (PLANO_TELHADOS_2.md, R7 — 08/12/2026, his «Sim,
começa» / «Sim, lote 2»; Marec #78).

They live in the ROOF'S RECORD, as its chimneys and dormers do: ``sol`` =
a list, ONE item per slope they cover —

    {"x", "y"   the click that found the slope (plan metres),
     "size"     "228x113" | "170x100" (cm, the market's two),
     "orient"   "portrait" (its long side up the slope) | "landscape",
     "mount"    "top" (on rails, 5 cm over the roof) | "in" (built in),
     "W"        its watts (580 / 370 by its size, his to change),
     "n"        how many — None: as many as fit,
     — on a FLAT roof (lot 2) —
     "face"     "north" | "south": the way its rows look (the project's
                North — ``project.north_deg``, given the build as ``_north``),
     "tilt"     their slope on their frames, degrees (15 to start)}

The panels themselves are never stored: laid out again at every build —
the roof changes, a chimney moves, they rearrange themselves. 30 cm off
the roof's edges (eaves, ridge, hips, valleys, verges; a flat roof's
parapet) and round what stands on it (chimneys, dormers, roof windows,
openings).

- A PITCHED slope: on it, true size; rows along the eaves, 2 cm between
  panels, in each row as many as fit CENTRED in the room it has (a hip's
  slope: a trapezoid, as built). On rails (On top) or in it (Built in).
- A FLAT roof: rows square to the way they look, each panel tilted on
  aluminium frames (its low edge 15 cm over the roof); between two rows,
  twice a row's height — a winter sun at ~26° throws no shade at noon.

With a number: the ones nearest the middle of the whole, a compact block.
Pure geometry (no Qt): ``roofcut.apply`` adds the faces.
"""
from __future__ import annotations

import math

#: the market's panels: key → (width, length) m (its short and long side)
SIZES = {"228x113": (1.134, 2.278), "170x100": (1.00, 1.70)}
#: their watts, by default (his to change, in the roof's window)
WATTS = {"228x113": 580, "170x100": 370}
W_RANGE = (50, 1000)
N_RANGE = (1, 999)
ORIENTS = ("portrait", "landscape")
MOUNTS = ("top", "in")
FACES = ("north", "south")
DEFAULTS = {"size": "228x113", "orient": "portrait", "mount": "top",
            "face": "south", "tilt": 15}
TILT_RANGE = (5, 35)

EDGE = 0.30              # m, off the slope's edges and what stands on it
GAP = 0.02               # m, between two panels
T = 0.035                # m, a panel's thickness (its frame)
FRAME_W = 0.03           # m, its frame round the glass, seen from above
GLASS_DOWN = 0.003       # m, the glass under the frame's top
RAIL = 0.05              # m, «On top»: the panel's underside over the roof
RAIL_W = 0.04            # m, a rail's width (and height, under the panel)
IN_DOWN = 0.02           # m, «Built in»: the panel's underside in the roof
IN_FLASH = 0.06          # m, … its flashing round the whole, on the roof
IN_FLASH_T = 0.005       # m, … that flashing's thickness
FLAT = 3.0               # °, under this the roof is a flat one
CLEAR = 0.15             # m, a flat roof's row: its low edge over the roof
SHADE = 2.0              # × a row's height, between two rows (flat roof)
POST = 0.04              # m, a frame's post / foot rail (square)
EPS = 0.001              # m, nothing coplanar

GLASS_COLOR = (0.09, 0.13, 0.27, 1.0)
FRAME_COLOR = (0.21, 0.22, 0.24, 1.0)     # (not a glass roof's frame)
RAIL_COLOR = (0.68, 0.69, 0.71, 1.0)

WHY_GLASS = "A glass roof takes no solar panels — make it Solid first"
WHY_ROOM = ("No panel fits on that slope — 30 cm off its edges and round "
            "what stands on it")
WHY_SLOPE = "Click on a slope of a roof"


def _clamp(v, lo, hi, d):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return d
    if v != v:                                  # NaN
        return d
    return min(max(v, lo), hi)


def clean_one(it: dict) -> dict | None:
    """One slope's panels, every key in range — None: not one."""
    try:
        x, y = round(float(it["x"]), 4), round(float(it["y"]), 4)
    except (TypeError, ValueError, KeyError):
        return None
    if x != x or y != y:
        return None
    size = it.get("size") if it.get("size") in SIZES else DEFAULTS["size"]
    out = {"x": x, "y": y, "size": size,
           "orient": it.get("orient") if it.get("orient") in ORIENTS
           else DEFAULTS["orient"],
           "mount": it.get("mount") if it.get("mount") in MOUNTS
           else DEFAULTS["mount"],
           "W": int(round(_clamp(it.get("W"), *W_RANGE, WATTS[size])))}
    n = it.get("n")
    if n is not None:
        try:
            out["n"] = int(round(_clamp(n, *N_RANGE, 1)))
        except (TypeError, ValueError):
            pass
    if "face" in it or "tilt" in it:
        # (a flat roof's: the way its rows look, their tilt)
        out["face"] = it.get("face") if it.get("face") in FACES \
            else DEFAULTS["face"]
        out["tilt"] = round(_clamp(it.get("tilt"), *TILT_RANGE,
                                   DEFAULTS["tilt"]), 1)
    return out


def clean(lst) -> list:
    out = []
    for it in lst or []:
        if isinstance(it, dict):
            got = clean_one(it)
            if got is not None:
                out.append(got)
    return out


def label(it: dict) -> str:
    """«228 × 113» (cm)."""
    a, b = it.get("size", DEFAULTS["size"]).split("x")
    return f"{a} × {b}"


def dims(it: dict) -> tuple:
    """(along its row, up its own slope) of one panel, m."""
    w, ln = SIZES.get(it.get("size"), SIZES[DEFAULTS["size"]])
    return (ln, w) if it.get("orient") == "landscape" else (w, ln)


def plane_of(it: dict, planes):
    from . import roofcut as RC
    return RC.plane_at(planes, it["x"], it["y"])


def is_flat(pl) -> bool:
    return pl.angle < FLAT


def facing(it: dict, north: float = 0.0) -> tuple:
    """The plan way a flat roof's rows look (unit): the project's North
    (``north`` degrees clockwise from +Y) or its South."""
    a = math.radians(north)
    nx, ny = math.sin(a), math.cos(a)
    return (nx, ny) if it.get("face") == "north" else (-nx, -ny)


class _Way:
    """How a slope's panels lie: its plan ↔ (s, z) — s along the rows,
    z across them (up a pitched slope; on a flat roof, away from the way
    they look) — each panel's (s, z) size, the room between two rows."""

    def __init__(self, it: dict, pl, north: float = 0.0):
        self.pl = pl
        self.flat = is_flat(pl)
        w, ln = dims(it)
        self.w, self.ln = w, ln
        if self.flat:
            dx, dy = facing(it, north)
            self.V = (-dx, -dy)                 # away from the sun
            self.U = (self.V[1], -self.V[0])    # U × V = up
            t = math.radians(float(it.get("tilt", DEFAULTS["tilt"])))
            self.cos, self.sin = math.cos(t), math.sin(t)
            self.depth = ln * self.cos          # its plan depth
            self.rise = ln * self.sin
            # (its top edge over the next one's low edge: its rise)
            self.gap = max(GAP, SHADE * self.rise)
        else:
            self.depth, self.gap = ln, GAP

    def local(self, x: float, y: float) -> tuple:
        if not self.flat:
            return self.pl.local(x, y)
        return (x * self.U[0] + y * self.U[1], x * self.V[0] + y * self.V[1])

    def to_local(self, geom):
        """A plan shape in (s, z) (on a slope: taken up onto it, true
        size)."""
        from shapely.ops import transform

        def f(x, y, z=None):
            got = [self.local(px, py) for px, py in zip(x, y)]
            return tuple(g[0] for g in got), tuple(g[1] for g in got)
        try:
            return transform(f, geom).buffer(0)
        except Exception:  # noqa: BLE001 — nothing kept off
            return None

    def plan(self, s: float, z: float) -> tuple:
        """(x, y) of a flat roof's (s, z)."""
        return (s * self.U[0] + z * self.V[0], s * self.U[1] + z * self.V[1])


def _to_local(pl, geom):
    """A plan shape taken up onto a slope: its (s, z), true size."""
    from shapely.ops import transform

    def f(x, y, z=None):
        got = [pl.local(px, py) for px, py in zip(x, y)]
        return tuple(g[0] for g in got), tuple(g[1] for g in got)
    try:
        return transform(f, geom).buffer(0)
    except Exception:  # noqa: BLE001 — nothing kept off
        return None


def _parapet(r: dict) -> float:
    """A flat roof's parapet's thickness (0: none)."""
    if r.get("kind") != "flat" or float(r.get("parapet", 0.0) or 0.0) <= 0:
        return 0.0
    return float(r.get("pt", 0.15))


def _free(r: dict, planes, way: _Way):
    """The room for panels, in the way's (s, z)."""
    from shapely.ops import unary_union
    from . import roofcut as RC
    from . import roofdormer as DM
    pl = way.pl
    if way.flat:
        # inside its parapet: its outline only — its openings (holes in
        # its slab, read back from its faces) kept off below, 30 cm, as
        # everything on it (not the parapet's thickness more)
        from shapely.geometry import Polygon
        room = Polygon(pl.poly.exterior).buffer(-(EDGE + _parapet(r)),
                                                join_style=2)
        room = way.to_local(room) if not room.is_empty else room
    else:
        room = pl.local_poly().buffer(-EDGE, join_style=2)
    if room is None or room.is_empty:
        return room
    got = []
    for g in DM.footprints(r, planes) + RC._hole_polys(r):
        loc = way.to_local(g)
        if loc is not None and not loc.is_empty:
            got.append(loc.buffer(EDGE, join_style=2))
    if got:
        room = room.difference(unary_union(got))
    return room


def _intervals(free, za, zb, s0, s1):
    """The stretches [a, b] of s where a band [za, zb] up the slope is all
    in ``free`` — between the bits of the band outside it."""
    from shapely.geometry import box
    band = box(s0 - 1.0, za, s1 + 1.0, zb)
    out_of = band.difference(free)
    cuts = []
    for g in getattr(out_of, "geoms", [out_of]):
        if g.is_empty or g.area < 1e-9:
            continue
        a, _z0, b, _z1 = g.bounds
        cuts.append((a, b))
    cuts.sort()
    merged = []
    for a, b in cuts:
        if merged and a <= merged[-1][1] + 1e-9:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    out = []
    for (_a0, b0), (a1, _b1) in zip(merged, merged[1:]):
        if a1 - b0 > 1e-6:
            out.append((b0, a1))
    return out


def _rows(free, w: float, ln: float, start: float, gap: float) -> list:
    """Panels (s0, z0, s1, z1) — rows across from ``start``, ``gap``
    between two, each run of a row as many as fit, centred in its
    stretch."""
    s0, zlo, s1, zhi = free.bounds
    out = []
    z = start
    while z + ln <= zhi + 1e-9:
        for a, b in _intervals(free, z + 1e-7, z + ln - 1e-7, s0, s1):
            k = int((b - a + GAP + 1e-9) // (w + GAP))
            if k <= 0:
                continue
            used = k * w + (k - 1) * GAP
            sa = a + (b - a - used) / 2
            for i in range(k):
                p = sa + i * (w + GAP)
                out.append((p, z, p + w, z + ln))
        z += ln + gap
    return out


TRIES = 12               # the rows' start tried this many ways


def _laid(r: dict, planes, it: dict, way: _Way) -> list:
    free = _free(r, planes, way)
    if free is None or free.is_empty or free.area < 0.1:
        return []
    w, ln = way.w, way.depth
    _s0, zlo, _s1, zhi = free.bounds
    best, key = [], None
    pitch = ln + way.gap
    for k in range(TRIES):
        start = zlo + pitch * k / TRIES
        got = _rows(free, w, ln, start, way.gap)
        if not got:
            continue
        top = max(p[3] for p in got)
        # the most; of as many, the one the most centred across the rows
        kk = (len(got), -abs((start - zlo) - (zhi - top)))
        if key is None or kk > key:
            best, key = got, kk
    n = it.get("n")
    if n is not None and len(best) > n:
        cs = sum((p[0] + p[2]) / 2 for p in best) / len(best)
        cz = sum((p[1] + p[3]) / 2 for p in best) / len(best)
        best = sorted(best, key=lambda p: (((p[0] + p[2]) / 2 - cs) ** 2 +
                                           ((p[1] + p[3]) / 2 - cz) ** 2,
                                           p[1], p[0]))[:n]
        best.sort(key=lambda p: (p[1], p[0]))
    return best


def layout(r: dict, planes, it: dict, pl=None, north=None) -> list:
    """The panels [(s0, z0, s1, z1)] in their way's (s, z) — [] none.
    (``north``: the project's; by default the one the build gave ``r``.)"""
    pl = pl or plane_of(it, planes)
    if pl is None:
        return []
    if north is None:
        north = float(r.get("_north", 0.0) or 0.0)
    return _laid(r, planes, it, _Way(it, pl, north))


def at(r: dict, planes, x: float, y: float) -> int | None:
    """The index of the panels on the slope under (x, y) — None."""
    from . import roofcut as RC
    pl = RC.plane_at(planes, x, y)
    if pl is None:
        return None
    for i, it in enumerate(r.get("sol") or []):
        if plane_of(it, planes) is pl:
            return i
    return None


def placed(planes, x: float, y: float, opts: dict) -> dict:
    """The bar's panels on the slope under (x, y) — on a flat roof, its
    rows looking the bar's way, tilted as ``opts["tilt"]`` (15°)."""
    from . import roofcut as RC
    size = opts.get("size") if opts.get("size") in SIZES \
        else DEFAULTS["size"]
    rec = {"x": x, "y": y, "size": size, "orient": opts.get("orient"),
           "mount": opts.get("mount"), "W": WATTS[size]}
    pl = RC.plane_at(planes, x, y) if planes else None
    if pl is not None and is_flat(pl):
        rec.update(face=opts.get("face"),
                   tilt=opts.get("tilt", DEFAULTS["tilt"]))
    return clean_one(rec)


def redressed(it: dict, opts: dict, planes=()) -> dict:
    """``it`` as the bar says now (its number and tilt kept; its watts the
    new size's when the size changes)."""
    got = placed(planes, it["x"], it["y"],
                 dict(opts, tilt=it.get("tilt", DEFAULTS["tilt"])))
    if got["size"] == it.get("size"):
        got["W"] = it.get("W", got["W"])
    if it.get("n") is not None:
        got["n"] = it["n"]
    return got


def why(r: dict, planes, it: dict, north=None) -> str | None:
    """Why panels ``it`` cannot go on roof ``r`` — None: they can."""
    if r.get("kind") == "tower":        # (rooftower: nothing cut in it)
        from .rooftower import WHY as _TOWER_WHY
        return _TOWER_WHY
    if r.get("cover") == "glass":
        return WHY_GLASS
    pl = plane_of(it, planes)
    if pl is None:
        return WHY_SLOPE
    if not layout(r, planes, it, pl, north):
        return WHY_ROOM
    return None


# ── the faces ─────────────────────────────────────────────────────────────

def _groups(rects: list) -> list:
    """The panels in runs: side by side in one row — [[rect…]…]."""
    out = []
    for p in sorted(rects, key=lambda p: (round(p[1], 6), p[0])):
        g = out[-1] if out else None
        if g and abs(g[-1][1] - p[1]) < 1e-6 and \
                abs(p[0] - g[-1][2] - GAP) < 1e-4:
            g.append(p)
        else:
            out.append([p])
    return out


def _panel(F, p, cb: float, ct: float) -> list:
    """One panel: its frame (a ring, closed) and its glass in it, 3 mm
    under the frame's top, 1 mm off it all round."""
    from shapely.geometry import box
    from . import roofcut as RC
    s0, z0, s1, z1 = p
    outer = box(s0, z0, s1, z1)
    inner = box(s0 + FRAME_W, z0 + FRAME_W, s1 - FRAME_W, z1 - FRAME_W)
    out = RC.prism(F, outer.difference(inner), cb, ct, FRAME_COLOR)
    g = FRAME_W + EPS
    glass = RC.box_faces(F, s0 + g, s1 - g, z0 + g, z1 - g, cb + 0.005,
                         ct - GLASS_DOWN, GLASS_COLOR)
    return out + glass


def _sloped(it: dict, pl, rects: list) -> list:
    """A pitched slope's panels: on rails, or built in."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    from . import roofcut as RC
    out = []
    fr = RC.window_frame(pl)

    def F(a, b, h):
        return RC._xyz(fr, a, b, h)
    th = RC.thick(pl)
    if it.get("mount") == "in":
        cb, ct = th - IN_DOWN, th - IN_DOWN + T
        # its flashing round the whole, the panels through it (1 mm off
        # each: nothing coplanar)
        whole = unary_union([box(*p).buffer(GAP, join_style=2)
                             for p in rects]).buffer(IN_FLASH - GAP,
                                                     join_style=2)
        holes = unary_union([box(*p).buffer(EPS, join_style=2)
                             for p in rects])
        out += RC.prism(F, whole.difference(holes), th + EPS,
                        th + IN_FLASH_T, RAIL_COLOR)
    else:
        cb, ct = th + RAIL, th + RAIL + T
        # two rails under each run, a quarter of its length in from each
        # end, 5 cm past its ends
        for g in _groups(rects):
            a, b = g[0][0] - 0.05, g[-1][2] + 0.05
            z0, z1 = g[0][1], g[0][3]
            for q in (0.25, 0.75):
                zc = z0 + (z1 - z0) * q
                out += RC.box_faces(F, a, b, zc - RAIL_W / 2,
                                    zc + RAIL_W / 2, th + EPS,
                                    th + RAIL - EPS, RAIL_COLOR)
    for p in rects:
        out += _panel(F, p, cb, ct)
    return out


def _tilted(way: _Way, rects: list) -> list:
    """A flat roof's rows: each panel tilted on its frames — a foot rail
    along the run at its front and its back, a post up to the panel at
    each end of the run and between two panels."""
    from . import roofcut as RC
    pl = way.pl
    U, V = way.U, way.V
    c, s = way.cos, way.sin
    out = []
    for g in _groups(rects):
        z0 = g[0][1]
        ox, oy = way.plan(0.0, z0)
        top = pl.z(ox, oy) + pl.dz            # the roof's top (level)
        zl = top + CLEAR                      # the panels' low edge

        def F(a, b, h, ox=ox, oy=oy, zl=zl):
            # a along the row, b up the panel, h square to it (out)
            return (ox + a * U[0] + b * c * V[0] - h * s * V[0],
                    oy + a * U[1] + b * c * V[1] - h * s * V[1],
                    zl + b * s + h * c)

        def G(a, b, h, ox=ox, oy=oy, top=top):
            # level: a along the row, b across it (from the row's front)
            return (ox + a * U[0] + b * V[0], oy + a * U[1] + b * V[1],
                    top + h)
        a0, a1 = g[0][0] - 0.05, g[-1][2] + 0.05
        d = way.depth
        feet = ((0.02, 0.02 + POST), (d - 0.02 - POST, d - 0.02))
        for b0, b1 in feet:                   # the foot rails, on the roof
            out += RC.box_faces(G, a0, a1, b0, b1, EPS, POST, RAIL_COLOR)
        posts = [g[0][0] + 0.10] + [(p[2] + q[0]) / 2
                                    for p, q in zip(g, g[1:])] + \
            [g[-1][2] - 0.10]
        for a in posts:
            for b0, b1 in feet:               # a post up to the panel's
                bm = (b0 + b1) / 2            # underside, where it stands
                h1 = CLEAR + bm * s / c - EPS
                out += RC.box_faces(G, a - POST / 2, a + POST / 2, b0, b1,
                                    POST + EPS, h1, RAIL_COLOR)
        for p in g:
            out += _panel(F, (p[0], 0.0, p[2], way.ln), 0.0, T)
    return out


def faces(r: dict, planes) -> list:
    """Every slope's panels of roof ``r``: their frames, glass, rails (On
    top), flashing (Built in) or frames (a flat roof)."""
    out = []
    if r.get("cover") == "glass":
        return out
    north = float(r.get("_north", 0.0) or 0.0)
    for it in r.get("sol") or []:
        pl = plane_of(it, planes)
        if pl is None:
            continue
        way = _Way(it, pl, north)
        rects = _laid(r, planes, it, way)
        if not rects:
            continue
        out += _tilted(way, rects) if way.flat else _sloped(it, pl, rects)
    return out


def plan_rects(r: dict, planes, it: dict, north=None) -> list:
    """Panels ``it`` of roof ``r`` in plan: [[(x, y)…4]] — a tilted row's
    panel as seen from above (its depth), for the roof plan sheet."""
    from . import roofcut as RC
    pl = plane_of(it, planes)
    if pl is None or r.get("cover") == "glass":
        return []
    if north is None:
        north = float(r.get("_north", 0.0) or 0.0)
    way = _Way(it, pl, north)
    rects = _laid(r, planes, it, way)
    out = []
    if way.flat:
        for s0, z0, s1, _z1 in rects:
            out.append([way.plan(s, z) for s, z in
                        ((s0, z0), (s1, z0), (s1, z0 + way.depth),
                         (s0, z0 + way.depth))])
        return out
    o3, e1, e2, _n = RC.window_frame(pl)
    for a0, b0, a1, b1 in rects:
        out.append([(o3[0] + a * e1[0] + b * e2[0],
                     o3[1] + a * e1[1] + b * e2[1])
                    for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))])
    return out


# ── the quantities ────────────────────────────────────────────────────────

def counted(doc: dict, r: dict, li: dict) -> list:
    """[(item, panels, m² of panels)] of roof ``r`` (its level ``li``:
    levels_info's) — for the quantities."""
    from . import roofplanes as RP
    from . import structure as S
    if not r.get("sol") or r.get("cover") == "glass":
        return []
    wall_t = max((float(w["t"]) for w in doc.get("walls") or []
                  if w.get("level") == r.get("level")), default=0.20)
    base = S.roof_base(r, li)
    north = north_of(doc)
    try:
        planes = RP.roof_planes(r, base, wall_t)
    except Exception:  # noqa: BLE001 — its slopes unread: none counted
        return []
    out = []
    for it in r["sol"]:
        n = len(layout(r, planes, it, None, north))
        if n:
            w, ln = SIZES[it["size"]]
            out.append((it, n, n * w * ln))
    return out


def north_of(doc: dict) -> float:
    """The project's North, degrees clockwise from +Y."""
    try:
        return float((doc.get("project") or {}).get("north_deg", 0.0)
                     or 0.0)
    except (TypeError, ValueError):
        return 0.0


def kwp(it: dict, n: int) -> float:
    return n * float(it.get("W", WATTS.get(it.get("size"), 0))) / 1000.0
