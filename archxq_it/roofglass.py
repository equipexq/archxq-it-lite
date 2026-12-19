# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A GLASS ROOF — «Covering: Glass» (PLANO_TELHADOS_2.md, R2 — 05/12/2026,
his go: «pode começar direto pelo código»).

The roof stays what it is (a gable stays a gable, its slope, overhangs,
height); only what COVERS it changes: on each of its slopes
(``roofplanes``) a frame of glazing bars — a rectangular grid, or any
pattern of the library (``pattern``, the same record as a wall's: Tools ▸
Patterns with the roof selected puts it in, nothing made twice) — with
glass panes between, some of them OPAQUE panels if asked (a band at the
eaves / at the ridge, every other row, or a whole side: a north light —
glass on one side, panels on the other). A rectangle roof's end walls
(a gable's triangles, a shed's trapezoids and high wall) may be glass
too, or left open.

The record (``model``) keeps, all optional (none = a solid roof as
before):
    cover  "glass"
    ga     the bars' spacing along the eaves (m, about — whole panes)
    gu     … up the slope (m, about)
    gw     a bar's width (m, seen from above)   gd  its depth (m)
    gfc    the frame's colour (``curtain.FRAMES`` key)
    ggc    the glass's colour (``curtain.GLASSES`` key)
    gon    "all" | "a" | "b": glass on every slope, or on one side only
           (two-slope roofs; the other side opaque panels)
    gop    "none" | "eaves" | "ridge" | "rows": opaque panels where
    gob    the band's width (m)
    gopc   the panels' colour (``curtain.BANDS`` key)
    gend   "wall" | "glass" | "open": a rectangle roof's end walls
    pattern  a pattern instead of the rectangular grid (Pro)
Pure geometry, in the Lite too (it builds a Pro file's roofs): the
patterns module only when a roof has one and it is there."""
from __future__ import annotations

from . import curtain as CW
from . import roofplanes as RP

#: the kinds that can be glass (a mansard's steep sides and a hidden
#: roof behind its parapet stay solid — not a glass roof anyone builds)
KINDS = ("flat", "shed", "gable", "hip", "butterfly")
GLASS_T = 0.012          # m, the panes
PANEL_T = 0.02           # m, an opaque panel
GAP = 0.001              # m, a pane kept off the bars (nothing coplanar)

DEFAULTS = {"ga": 1.25, "gu": 1.0, "gw": 0.05, "gd": 0.10,
            "gfc": "dark", "ggc": "clear", "gon": "all", "gop": "none",
            "gob": 1.0, "gopc": "white", "gend": "wall"}
#: (lo, hi) of every size kept
SIZES = {"ga": (0.3, 6.0), "gu": (0.3, 6.0), "gw": (0.02, 0.30),
         "gd": (0.03, 0.50), "gob": (0.2, 20.0)}
CHOICES = {"gfc": tuple(CW.FRAMES), "ggc": tuple(CW.GLASSES),
           "gon": ("all", "a", "b"),
           "gop": ("none", "eaves", "ridge", "rows"),
           "gopc": tuple(k for k in CW.BANDS if CW.BANDS[k] is not None),
           "gend": ("wall", "glass", "open")}
KEYS = ("cover",) + tuple(SIZES) + tuple(CHOICES)


def clean(e: dict) -> dict:
    """The glass keys of a roof as stored (``model``): known values, sizes
    in range; {} for a solid roof. (Its ``pattern``: ``model`` keeps it as
    every element's.)"""
    if (e or {}).get("cover") != "glass":
        return {}
    out = {"cover": "glass"}
    for k, (lo, hi) in SIZES.items():
        try:
            out[k] = round(min(max(float(e.get(k, DEFAULTS[k])), lo), hi), 4)
        except (TypeError, ValueError):
            out[k] = DEFAULTS[k]
    for k, opts in CHOICES.items():
        v = e.get(k)
        out[k] = v if v in opts else DEFAULTS[k]
    return out


def glazed(r: dict) -> bool:
    """Built as glass: «Covering: Glass» on a kind that can be."""
    return (r or {}).get("cover") == "glass" and r.get("kind") in KINDS


def why_not(r: dict) -> str | None:
    """None: the roof can be glass — else why not (the window says it)."""
    if r.get("kind") in KINDS:
        return None
    return "A mansard and a hidden roof stay solid: make it a gable, a " \
           "hip, a shed, a butterfly or a flat roof for glass."


def settings(r: dict) -> dict:
    """Every glass setting of the roof, the defaults filled in, its
    pattern (``_pat``: None for the rectangular grid)."""
    got = clean(dict(r, cover="glass"))
    got["_pat"] = _pattern(r)
    return got


def _pattern(r: dict):
    """The roof's pattern, cleaned — None: none, or not here (the Lite)."""
    raw = r.get("pattern")
    if not isinstance(raw, dict) or not raw.get("id"):
        return None
    try:
        from . import patterns as PT
        from . import patternwall as PW
    except ImportError:
        return None
    rec = PW.clean(raw)
    if rec is None or PT.get(rec["id"]) is None:
        return None
    return rec


def colors(g: dict) -> tuple:
    """(frame, glass, panel) rgba."""
    return (CW.FRAMES.get(g["gfc"], CW.FRAMES["dark"]),
            CW.GLASSES.get(g["ggc"], CW.GLASSES["clear"]),
            CW.BANDS.get(g["gopc"]) or CW.BANDS["white"])


def part_colors() -> set:
    """Every colour a glass roof's own pieces carry (rgb, 3 places) —
    ``materials.roof_part`` keeps them (the glass stays see-through)."""
    out = set()
    for d in (CW.FRAMES, CW.GLASSES, CW.BANDS):
        for c in d.values():
            if c is not None:
                out.add(tuple(round(v, 3) for v in c[:3]))
    return out


# ── a flat solid on a plane, made thick ──────────────────────────────────

def _newell(loop):
    nx = ny = nz = 0.0
    for i in range(len(loop)):
        a, b = loop[i], loop[(i + 1) % len(loop)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return nx, ny, nz


def slab(solid, P, out_dir, c0: float, c1: float, color) -> list:
    """The solid (shapely, a plane's (s, z)) made thick from ``c0`` to
    ``c1`` across it — its two faces and its sides, each turned out
    (``P(s, c, z)`` → world, ``out_dir`` a plane vector → world)."""
    from shapely.geometry.polygon import orient
    out = []

    def turned(loop, want):
        n = _newell(loop)
        if n[0] * want[0] + n[1] * want[1] + n[2] * want[2] < 0:
            return list(reversed(loop)), True
        return loop, False
    front, back = out_dir(0, 0, -1), out_dir(0, 0, 1)
    for g in getattr(solid, "geoms", [solid]):
        if g.is_empty or g.geom_type != "Polygon" or g.area < 1e-8:
            continue
        g = orient(g, 1.0)
        ext = list(g.exterior.coords)[:-1]
        ints = [list(r.coords)[:-1] for r in g.interiors]
        for c, want in ((c0, front), (c1, back)):
            loop, flip = turned([P(s, c, z) for s, z in ext], want)
            holes = [[P(s, c, z) for s, z in r] for r in ints]
            if flip:
                holes = [list(reversed(h)) for h in holes]
            out.append({"loop": loop, "holes": holes, "color": color})
        for ring in [ext] + ints:
            k = len(ring)
            for i in range(k):
                (sa, za), (sb, zb) = ring[i], ring[(i + 1) % k]
                ds, dz = sb - sa, zb - za
                if abs(ds) + abs(dz) < 1e-9:
                    continue
                loop = [P(sa, c0, za), P(sb, c0, zb), P(sb, c1, zb),
                        P(sa, c1, za)]
                out.append({"loop": turned(loop, out_dir(dz, -ds, 0))[0],
                            "holes": [], "color": color})
    return out


# ── the grid ─────────────────────────────────────────────────────────────

def _cuts(lo: float, hi: float, about: float) -> list:
    """Where the bars go between lo and hi: whole panes of about ``about``."""
    n = max(1, int(round((hi - lo) / max(about, 1e-6))))
    step = (hi - lo) / n
    return [lo + i * step for i in range(1, n)]


def _grid(region, g: dict):
    """(bars, panes, rows): the rectangular grid in a slope's (s, z) —
    a border all round, bars along and up; the panes between, 1 mm off;
    ``rows`` the z of the row lines (for «rows»)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    bw = float(g["gw"])
    s0, z0, s1, z1 = region.bounds
    bits = [_border(region, bw, g.get("_shared") or ())]
    zs = _cuts(z0, z1, float(g["gu"]))
    for s in _cuts(s0, s1, float(g["ga"])):
        bits.append(LineString([(s, z0 - 1), (s, z1 + 1)])
                    .buffer(bw / 2, cap_style=2))
    for z in zs:
        bits.append(LineString([(s0 - 1, z), (s1 + 1, z)])
                    .buffer(bw / 2, cap_style=2))
    bars = unary_union(bits).intersection(region)
    panes = region.difference(bars.buffer(GAP, join_style=2))
    return bars, panes, [z0] + zs + [z1]


def _border(region, bw: float, shared=()):
    """The frame all round a slope: ``bw`` wide — half as wide along an
    edge it SHARES with the next slope (a hip, a ridge, a valley: the two
    halves make one bar there, never two side by side)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    inner = region.buffer(-bw, join_style=2)
    full = region.difference(inner) if not inner.is_empty else region
    if not shared:
        return full
    from shapely.geometry.polygon import orient
    ring = list(orient(region, 1.0).exterior.coords)
    strips = []
    for a, b in zip(ring, ring[1:]):
        seg = LineString([a, b])
        if seg.length < 1e-9:
            continue
        half = any(seg.centroid.distance(s) < 1e-4 for s in shared)
        # (inside = left of a counter-clockwise ring)
        strips.append(seg.buffer(bw / 2 if half else bw, single_sided=True,
                                 cap_style=2, join_style=2))
    return unary_union(strips).intersection(region)


def _opaque(g: dict, side_opaque: bool, cz: float, z0: float, z1: float,
            rows: list) -> bool:
    """A pane at height cz (on its slope, z0 … z1) opaque?"""
    if side_opaque:
        return True
    mode, w = g["gop"], float(g["gob"])
    if mode == "eaves":
        return cz < z0 + w
    if mode == "ridge":
        return cz > z1 - w
    if mode == "rows":
        i = sum(1 for z in rows[1:-1] if z < cz)
        return i % 2 == 1
    return False


def glaze(region, P, out_dir, g: dict, c0: float = 0.0,
          side_opaque: bool = False) -> list:
    """A glazed surface: ``region`` (shapely, a plane's (s, z)) framed and
    filled — the bars from ``c0`` to ``c0`` + depth across it, the panes
    in the middle of their depth (a pattern: the glass over it)."""
    from shapely.geometry import Polygon
    fc, gc, pc = colors(g)
    gd = float(g["gd"])
    out = []
    polys = [p for p in getattr(region, "geoms", [region])
             if isinstance(p, Polygon) and p.area > 1e-4]
    for reg in polys:
        z0, z1 = reg.bounds[1], reg.bounds[3]
        pat = g.get("_pat")
        if pat is not None:
            from . import patternels as PE
            rec = dict(pat)
            rec.setdefault("frame", float(g["gw"]))
            rec["color"] = list(fc)          # (its bars: the frame's colour)
            parts = [{"outer": list(reg.exterior.coords)[:-1],
                      "holes": [list(h.coords)[:-1]
                                for h in reg.interiors]}]
            out += PE.slab_fill(rec, parts, c0, c0 + gd, color=fc,
                                plane=(P, out_dir))
            top = reg.buffer(-GAP, join_style=2)
            t = PANEL_T if side_opaque else GLASS_T
            out += slab(top, P, out_dir, c0 + gd + GAP, c0 + gd + GAP + t,
                        pc if side_opaque else gc)
            continue
        bars, panes, rows = _grid(reg, g)
        out += slab(bars, P, out_dir, c0, c0 + gd, fc)
        mid = c0 + gd / 2
        for p in getattr(panes, "geoms", [panes]):
            if p.is_empty or p.geom_type != "Polygon" or p.area < 1e-5:
                continue
            if _opaque(g, side_opaque, p.centroid.y, z0, z1, rows):
                out += slab(p, P, out_dir, mid - PANEL_T / 2,
                            mid + PANEL_T / 2, pc)
            else:
                out += slab(p, P, out_dir, mid - GLASS_T / 2,
                            mid + GLASS_T / 2, gc)
    return out


# ── the roof ─────────────────────────────────────────────────────────────

def _side_opaque(g: dict, planes: list, pl) -> bool:
    """With «glass on one side»: this slope the other side (panels)?
    («a» = the first of the two, by the direction it rises to.)"""
    if g["gon"] == "all" or len(planes) != 2:
        return False
    first = min(planes, key=lambda p: (round(p.up[0], 6), round(p.up[1], 6)))
    return (pl is first) != (g["gon"] == "a")


def faces(r: dict, base: float, wall_t: float = 0.20) -> list:
    """The glass roof's faces: what the solid roof builds round it (its
    gable walls, the walls filled up to it, a parapet) — its ends glass
    or open when asked — and on every slope its glazing instead of the
    slab."""
    from . import structure as S
    g = settings(r)
    solid = RP.solid_of(r)
    solid.pop("pattern", None)
    solid["_glass"] = g
    built = S._roof_faces(solid, base, wall_t)
    slab_c = {tuple(round(v, 3) for v in c[:3])
              for c in (S.ROOF_COLOR, S.FLAT_COLOR)}
    out = [f for f in built if f.get("color") is None
           or tuple(round(v, 3) for v in f["color"][:3]) not in slab_c]
    planes = RP.from_faces(built, (S.ROOF_COLOR, S.FLAT_COLOR))
    for pl in planes:
        P, out_dir = pl.frame()
        out += glaze(pl.local_poly(), P, out_dir,
                     dict(g, _shared=_shared_of(pl, planes)),
                     side_opaque=_side_opaque(g, planes, pl))
    return out


def _shared_of(pl, planes) -> list:
    """The edges of a slope it shares with another (a hip, a ridge, a
    valley) — in its own (s, z), as lines."""
    from shapely.geometry import LineString
    others = [q.poly.boundary for q in planes if q is not pl]
    if not others:
        return []
    pts = list(pl.poly.exterior.coords)
    got = []
    for a, b in zip(pts, pts[1:]):
        seg = LineString([a, b])
        if seg.length < 1e-6:
            continue
        mid = seg.interpolate(0.5, normalized=True)
        if any(o.distance(mid) < 1e-4 for o in others):
            got.append(LineString([pl.local(*a), pl.local(*b)]))
    return got


def count(r: dict, base: float, wall_t: float = 0.20) -> dict:
    """{"area", "glass", "panel" (m², true size along the slopes),
    "bars_m" (m of glazing bar: its plan's area over the bar's width)} —
    the slopes only (a glazed end wall: not counted yet)."""
    from . import structure as S
    g = settings(r)
    solid = RP.solid_of(r)
    solid.pop("pattern", None)
    built = S._roof_faces(solid, base, wall_t)
    planes = RP.from_faces(built, (S.ROOF_COLOR, S.FLAT_COLOR))
    got = {"area": 0.0, "glass": 0.0, "panel": 0.0, "bars_m": 0.0}
    bw = max(float(g["gw"]), 1e-3)
    for pl in planes:
        reg = pl.local_poly()
        got["area"] += reg.area
        side = _side_opaque(g, planes, pl)
        if g.get("_pat") is not None:
            inner = reg.buffer(-bw, join_style=2)
            got["panel" if side else "glass"] += reg.area
            got["bars_m"] += (reg.area - inner.area) / bw
            continue
        bars, panes, rows = _grid(reg, dict(g, _shared=_shared_of(pl,
                                                                   planes)))
        got["bars_m"] += bars.area / bw
        z0, z1 = reg.bounds[1], reg.bounds[3]
        for p in getattr(panes, "geoms", [panes]):
            if p.is_empty or p.geom_type != "Polygon":
                continue
            key = "panel" if _opaque(g, side, p.centroid.y, z0, z1, rows) \
                else "glass"
            got[key] += p.area
    return {k: round(v, 3) for k, v in got.items()}


def end_faces(poly_yz, x_mid: float, P, g: dict, wall_t: float) -> list:
    """A glazed END wall (a gable's triangle, a shed's trapezoid): its
    outline in (y, z) at x = ``x_mid`` (the wall's middle), the bars as
    deep as the glass roof's (never deeper than the wall)."""
    from shapely.geometry import Polygon

    def Pl(s, c, z):
        return P(x_mid + c, s, z)
    o = P(0.0, 0.0, 0.0)

    def out_dir(ds, dz, dc):
        q = P(dc, ds, dz)
        return (q[0] - o[0], q[1] - o[1], q[2] - o[2])
    try:
        reg = Polygon(poly_yz).buffer(0)
    except Exception:  # noqa: BLE001
        return []
    if reg.is_empty or reg.area < 1e-3:
        return []
    d = wall_depth(g, wall_t)
    return glaze(reg, Pl, out_dir, dict(g, gd=d, gop="none", _pat=None),
                 c0=-d / 2)


def wall_depth(g: dict, wall_t: float) -> float:
    """A glazed end wall's bars: the roof's depth, never past the wall."""
    return min(float(g["gd"]), max(wall_t - 0.004, 0.02))
