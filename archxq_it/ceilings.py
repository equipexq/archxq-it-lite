# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""FEATURE CEILINGS — Interior ▸ Ceilings (PLANO_FORROS.md; F0 prototype and
F1 element, 20/12/2026; Pro). Pure: math and shapely, no Qt, no host — the
Lite builds and keeps a Pro file's ceilings too.

A designed ceiling is a STACK OF LEVELS hung from the room's ceiling plane
(``top``: the underside of the plain ceiling, or of the slab above). Seen
from below it is a HEIGHT FIELD in plan: every point has the height of the
last level painted over it. From the field come

- the faces looking down (each piece at its own height),
- the RISERS: where two pieces of different height meet, an upright face
  belonging to the lower one, looking towards the higher one — a step, the
  side of a groove, of a spot's trim;
- the COVES: a level's edge kept short (a lip ``t`` high) with a gap behind
  it, ``c`` deep, where an LED strip lies — the light itself is done
  outside (Blender, Twinmotion: the face named «… · LED»).

Grooves of inlaid strips, board joints and spots are pieces of the field
too, a few mm up (or down) — so nothing is ever drawn twice in one plane.

THE ROOM'S FRAME: figures, grids, boards and spots are laid in the room's
own axes (its smallest rectangle round it: ``w`` along its long side) — a
building turned on the plot gets the same ceiling.

    {"outline": [(x, y)…] the room, "holes": [[…]…] (a column inside),
     "top": z of the ceiling plane, "mat": the plane's material,
     "levels": [level…] painted in order, "spots": [spot…]}

    level: {"shape": "ring" | "island",
            ring:   "inset" from the walls, "width" (None: all the inside),
            island: "figure" rect | diamond | circle | oval | drawn,
                    "w", "l" — or
                    "fit": the room's own size less this all round —,
                    "at" (dx, dy) off the room's centre, "angle" (degrees),
                    "copies": [(dx, dy, angle)…] more of it, united,
                    "grid": {"n": (nx, ny), "beam", "margin"} — coffers:
                    the cells of a grid (the figure unused),
            "frame": a band this wide (the figure made a frame, its inside
                    left to the levels under it),
            "corners": "sharp" | "round" | "chamfer" | "steps", "r",
                    "ns" (steps: how many in the corner, ``r`` all of them),
            drawn: "rings" its outline and holes in the room's frame (as
                    drawn in IngeTrazo, «From a shape…» — F4), "sc" its
                    size (×),
            "drop": below ``top``, "mat", "side": the risers' material,
            "band": (width, mat) the face's edge in another material,
            "inlays": [{"at": off the edge, "w", "mat"}…] strips sunk in it,
            "boards": {"w", "joint", "angle", "depth"} the face as boards
                    (deep, wide joints: slats),
            "cove": {"side": "inner" | "outer", "c", "t", "led"},
            "crown": {"key": a crown of the mouldings' library, "mat",
                    "on": "step" | "walls" | "both"} — swept in its inner
                    corners: against its own step, under the face over it,
                    and / or under it along the walls (F3)}

    spot:  {"level": index, "grid": (nx, ny), "margin"}
           | {"level": index, "every": m} (along a ring's middle)
           | {"at": [(x, y)…]},  "d" its diameter.

    "roses": [{"style": star | rings | square | recess, "d", "steps", "h"
              each step, "n" a star's points, "at" (dx, dy) off the room's
              middle, "mat"}…] — in relief down from what is over its middle
              (a recess: up into it, never past the ceiling plane) (F3)
    "pocket": {"w", "on": "windows" | "all", "lines": the room's sides it
              runs along (``spec_at`` finds them: the sides with a window
              or a curtain)} — a CURTAIN POCKET: a slot that wide up to the
              ceiling plane; the curtains under it go up into it (F3)

``faces(spec)`` → [{"loop", "holes", "mat", "up"?}…], loops of (x, y, z),
each counter-clockwise seen from where it shows.

THE ELEMENT (F1) — a record of «structure», on its level:

    {"type": "fceiling", "id", "name", "level",
     "seed": [x, y] a point inside its room — the room found again from the
             walls at every build: the walls move, it follows,
     "rings": the room's outline last found (used when the room is gone —
             it never vanishes unsaid),
     "kind": the preset it came from, "spec": {"mat", "levels", "spots"}}
"""
from __future__ import annotations

import copy
import math

from shapely import affinity, set_precision
from shapely.geometry import (GeometryCollection, LineString, MultiPolygon,
                              Point, Polygon)
from shapely.ops import unary_union

TYPE = "fceiling"
GRID = 1e-6             # m: every face's corners on it (``_snap``)
PREFIX = "ArchXQ · "    # materials.MAT_PREFIX (that module is not pure)
TOP_GAP = 0.001         # m: under the ceiling over it (coplanar: 1 mm)

#: the materials, by key: (its name after «ArchXQ · Ceiling · », colour,
#: the host's finish). LED, Spot, Inlay: named so that outside (Blender,
#: Twinmotion) one click makes them glow / shine.
MATS = {
    "gypsum": ("Gypsum", (0.93, 0.93, 0.91), None),
    "grey":   ("Grey", (0.76, 0.76, 0.75), None),
    "gold":   ("Inlay · Gold", (0.83, 0.64, 0.25), "metal"),
    "silver": ("Inlay · Silver", (0.78, 0.79, 0.80), "metal"),
    "black":  ("Inlay · Black", (0.12, 0.12, 0.12), "satin"),
    "oak":    ("Wood · Oak", (0.66, 0.47, 0.28), "satin"),
    "walnut": ("Wood · Walnut", (0.36, 0.20, 0.13), "satin"),
    "led":    ("LED", (1.00, 0.93, 0.78), None),
    "spot":   ("Spot", (0.98, 0.97, 0.92), None),
    "trim":   ("Spot trim", (0.86, 0.86, 0.86), "metal"),
}


def mat_name(key: str) -> str:
    return f"{PREFIX}Ceiling · {MATS[key][0]}" if key in MATS else key


def color(key: str) -> tuple:
    return MATS[key][1] if key in MATS else (0.9, 0.9, 0.9)


def finish(name: str) -> str | None:
    """The host's finish for one of ``mat_name``'s names."""
    for k, (n, _c, f) in MATS.items():
        if name == mat_name(k):
            return f
    return None


# ---- the presets ------------------------------------------------------------------
def _ring(inset, width, drop, **k):
    return dict({"shape": "ring", "inset": inset, "width": width,
                 "drop": drop, "mat": "gypsum"}, **k)


def _island(drop, **k):
    return dict({"shape": "island", "figure": "rect", "drop": drop,
                 "mat": "gypsum"}, **k)


def _cove(side="inner", c=0.14, t=0.05):
    return {"side": side, "c": c, "t": t}


_GOLD = [{"at": 0.03, "w": 0.025, "mat": "gold"}]


def _wave(L: float = 3.2, a: float = 0.55, w: float = 0.55) -> list:
    """An S band (F4's «Wave»): a drawn figure's rings — what «A shape you
    drew…» makes, here so the model has one to start from."""
    n = 24
    line = LineString([(-L / 2 + L * k / n,
                        a * math.sin(2 * math.pi * k / n)) for k in
                       range(n + 1)])
    g = line.buffer(w / 2, quad_segs=6, cap_style="round")
    return [[[round(x, 4), round(y, 4)] for x, y in
             list(g.exterior.coords)[:-1]]]

#: (group, key, label, tip, spec) — every one its own look, not just its
#: sizes (his ask, 20/12/2026: «para não ficarem todas iguais»)
PRESETS = (
    # CLASSIC — plaster, steps
    ("Classic", "single_step", "Single step",
     "One step down round the walls, the middle up", {"levels": [
         _ring(0.0, 0.50, 0.15)]}),
    ("Classic", "double_step", "Double step",
     "Two steps down to the walls", {"levels": [
         _ring(0.0, 0.45, 0.22), _ring(0.45, 0.40, 0.12)]}),
    ("Classic", "gold_steps", "Gold steps",
     "Three steps, a gold strip sunk in each, boards in the middle",
     {"levels": [
         _ring(0.0, 0.55, 0.20,
               inlays=[{"at": 0.40, "w": 0.02, "mat": "gold"}]),
         _ring(0.55, 0.45, 0.12, mat="grey", side="gypsum",
               band=(0.06, "gypsum"),
               inlays=[{"at": 0.30, "w": 0.02, "mat": "gold"}]),
         _ring(1.00, None, 0.05,
               boards={"w": 0.20, "joint": 0.006, "angle": 0},
               inlays=_GOLD)]}),
    ("Classic", "stepped_corners", "Stepped corners",
     "A step round the walls, each corner in steps", {"levels": [
         _ring(0.0, 0.40, 0.16, corners="steps", r=0.45, ns=3),
         _ring(0.40, 0.10, 0.08, corners="steps", r=0.45, ns=3,
               inlays=[{"at": 0.04, "w": 0.02, "mat": "gold"}])]}),
    ("Classic", "coffered", "Coffered",
     "A grid of deep cells between beams", {"levels": [
         _ring(0.0, None, 0.24),
         _island(0.06, grid={"n": (3, 2), "beam": 0.16, "margin": 0.30})]}),
    ("Classic", "dome", "Round recess",
     "A round recess up in the middle, lit all round", {"levels": [
         _ring(0.0, None, 0.20, cove=_cove("inner", 0.12, 0.05)),
         _island(0.02, figure="circle", fit=0.70)]}),
    ("Classic", "crowned", "Crown and step",
     "A step down round the walls, a crown moulding in each corner",
     {"levels": [
         _ring(0.0, 0.50, 0.15, crown={"key": "crown_classic",
                                       "mat": "gypsum", "on": "both"})]}),
    ("Classic", "rosette", "Rosette",
     "A step round the walls, a star rosette in the middle", {"levels": [
         _ring(0.0, 0.45, 0.12, crown={"key": "crown_bed", "mat": "gypsum",
                                       "on": "step"})],
      "roses": [{"style": "star", "d": 0.9, "n": 8, "steps": 3,
                 "h": 0.02, "mat": "gypsum"}]}),
    ("Classic", "chandelier", "Chandelier recess",
     "A dropped ceiling, a round recess up in steps in the middle",
     {"levels": [_ring(0.0, None, 0.18)],
      "roses": [{"style": "recess", "d": 1.3, "steps": 3, "h": 0.05,
                 "mat": "gypsum"}]}),
    ("Classic", "crowned_coffers", "Crowned coffers",
     "Deep cells between beams, a crown moulding round each", {"levels": [
         _ring(0.0, None, 0.26, crown={"key": "crown_step", "mat": "gypsum",
                                       "on": "step"}),
         _island(0.04, grid={"n": (3, 2), "beam": 0.20, "margin": 0.35})]}),
    # MODERN — shadow gaps, coves, floating panels
    ("Modern", "pocket", "Curtain pocket",
     "A lit drop round the walls, a slot by the windows for the curtains",
     {"levels": [_ring(0.0, 0.50, 0.20, cove=_cove())],
      "pocket": {"w": 0.18, "on": "windows"},
      "spots": [{"level": 0, "every": 1.2}]}),
    ("Modern", "shadow_gap", "Shadow gap",
     "A flat ceiling kept off the walls by a dark gap", {"levels": [
         _ring(0.04, None, 0.10)],
         "spots": [{"level": 0, "grid": (3, 2), "margin": 0.70}]}),
    ("Modern", "open_cove", "Open cove",
     "A drop round the walls, lit behind its edge", {"levels": [
         _ring(0.0, 0.45, 0.20, cove=_cove())],
         "spots": [{"level": 0, "every": 1.2}]}),
    ("Modern", "double_cove", "Double cove",
     "Two steps, each lit behind its edge", {"levels": [
         _ring(0.0, 0.40, 0.26, cove=_cove()),
         _ring(0.40, 0.40, 0.13, cove=_cove())]}),
    ("Modern", "rounded_cove", "Rounded cove",
     "An open cove with round corners", {"levels": [
         _ring(0.0, 0.55, 0.20, corners="round", r=0.45, cove=_cove())],
         "spots": [{"level": 0, "every": 1.2}]}),
    ("Modern", "floating", "Floating panel",
     "A panel hung under the ceiling, lit all round", {"levels": [
         _ring(0.70, None, 0.18, cove=_cove("outer", 0.14, 0.05))],
         "spots": [{"level": 0, "grid": (2, 2), "margin": 0.45}]}),
    ("Modern", "wave", "Wave",
     "An S-shaped panel hung under the ceiling, lit all round — draw "
     "your own with «A shape you drew…»", {"levels": [
         _island(0.16, figure="drawn", rings=_wave(),
                 cove=_cove("outer", 0.10, 0.04))]}),
    ("Modern", "oval", "Oval",
     "An oval up in a dropped ceiling, lit round it", {"levels": [
         _ring(0.0, None, 0.16, cove=_cove("inner", 0.12, 0.05)),
         _island(0.02, figure="oval", fit=0.65)],
         "spots": [{"level": 0, "every": 1.0}]}),
    # WOOD & PANEL
    # («Oak frame»: «Wood frame» is a framed wall's, translated as such)
    ("Wood & panel", "wood_frame", "Oak frame",
     "An oak frame hung off the ceiling, the middle lower, edged in oak",
     {"levels": [
         _ring(0.30, 0.22, 0.30, mat="oak", side="oak", cove=_cove()),
         _ring(0.85, None, 0.20, side="oak", band=(0.16, "oak"),
               cove=_cove("outer", 0.14, 0.05))],
      "spots": [{"level": 1, "grid": (2, 2), "margin": 0.55}]}),
    ("Wood & panel", "slatted", "Slatted centre",
     "Wooden slats in the middle, plaster round them", {"levels": [
         _ring(0.0, 0.60, 0.15, cove=_cove()),
         _ring(0.60, None, 0.05, mat="oak", side="oak",
               boards={"w": 0.09, "joint": 0.025, "angle": 90,
                       "depth": 0.04})]}),
    ("Wood & panel", "wood_border", "Wooden border",
     "Wood boards round the walls, plaster in the middle", {"levels": [
         _ring(0.0, 0.55, 0.10, mat="oak", side="oak",
               boards={"w": 0.12, "joint": 0.006, "angle": 0}),
         _ring(0.55, None, 0.02, inlays=_GOLD)]}),
    ("Wood & panel", "two_tone", "Two-tone",
     "Walnut boards, a white step round them, lit", {"levels": [
         _ring(0.0, None, 0.0, mat="walnut", side="walnut",
               boards={"w": 0.12, "joint": 0.006, "angle": 0}),
         _ring(0.45, 0.55, 0.14, cove=_cove("outer", 0.10, 0.04),
               boards={"w": 0.16, "joint": 0.006, "angle": 90})]}),
    # GEOMETRIC
    ("Geometric", "diamonds", "Diamond trio",
     "Three diamond frames hung under a board field, walnut border",
     {"levels": [
         _ring(0.0, 0.50, 0.10, mat="walnut", side="walnut",
               boards={"w": 0.12, "joint": 0.006, "angle": 0},
               cove=_cove("inner", 0.12, 0.04)),
         _ring(0.50, None, 0.0,
               boards={"w": 0.16, "joint": 0.006, "angle": 0}),
         _island(0.22, w=1.05, l=1.05, angle=45, at=(0.0, 0.72),
                 copies=[(0.0, 0.0, 45), (0.0, -0.72, 45)], frame=0.17,
                 mat="walnut", side="gypsum",
                 cove=_cove("outer", 0.08, 0.04))]}),
    ("Geometric", "diamond", "Diamond",
     "A diamond up in a dropped ceiling, a gold strip round it",
     {"levels": [
         _ring(0.0, None, 0.16, cove=_cove("inner", 0.12, 0.05)),
         _island(0.02, figure="diamond", fit=0.45, inlays=_GOLD)]}),
    ("Geometric", "star", "Square star",
     "Two square frames, one turned, hung in the middle", {"levels": [
         _ring(0.0, 0.40, 0.12),
         _island(0.20, w=1.40, l=1.40, frame=0.14, copies=[(0, 0, 45)],
                 cove=_cove("outer", 0.08, 0.04))]}),
    ("Geometric", "circles", "Circles",
     "Two round steps up, a gold strip in the inner one", {"levels": [
         _ring(0.0, None, 0.20),
         _island(0.11, figure="circle", fit=0.45),
         _island(0.03, figure="circle", fit=0.95, inlays=_GOLD)]}),
)

GROUPS = ("Classic", "Modern", "Wood & panel", "Geometric")
BY_KEY = {k: (g, lbl, tip, s) for g, k, lbl, tip, s in PRESETS}
DEFAULT_KIND = "open_cove"
#: F0's three (his references 1, 6 and 5) — the tests' samples
SAMPLES = {k: dict(BY_KEY[k][3], mat="gypsum")
           for k in ("gold_steps", "wood_frame", "diamonds")}


def preset(kind: str) -> dict:
    """A fresh copy of a preset's spec (the default's, for one unknown)."""
    s = BY_KEY.get(kind, BY_KEY[DEFAULT_KIND])[3]
    return clean_spec(dict(copy.deepcopy(s), mat=s.get("mat", "gypsum")))


EPS = 1e-6
GROOVE = 0.004          # an inlay sunk 4 mm
JOINT_UP = 0.003        # a board joint 3 mm deep
TRIM = 0.004            # a spot's trim 4 mm proud
SPOT_UP = 0.02          # its lens 2 cm up
ARC = 8                 # a round corner's steps (a quarter)
ROSE = -3               # (who) a rosette's / a recess's pieces
POCKET = -4             # (who) the curtain pocket's
CROWN_GAP = 0.001       # m: a crown off its riser / wall and the face over it
CROWN_MIN = 0.02        # m: a crown fitted to a step smaller than this: none
MITRE_MAX = 4.0         # a sharper corner is not mitred further (as along)
ROSE_STYLES = ("star", "rings", "square", "recess")
POCKET_BEND = 0.45      # m: a curtain pocket's inner corner, rounded


def crown_keys() -> tuple:
    """The mouldings a ceiling's inner corner takes: the library's crowns
    and coves (none in the Lite: the library is the Pro's)."""
    try:
        from . import mouldings as MO
    except ImportError:
        return ()
    return tuple(r[0] for r in MO.TABLE if r[1] in ("crown", "cove"))


def crown_outline(key: str) -> list:
    """Its closed outline in metres, (u out of the wall, v up) — [] in the
    Lite (it builds the one kept in the record: ``_clean_level``)."""
    try:
        from . import mouldings as MO
    except ImportError:
        return []
    for r in MO.TABLE:
        if r[0] == key:
            return MO.outline(r[3], r[4] if len(r) > 4 else None,
                              r[5] if len(r) > 5 else False)
    return []


# ---- plan geometry ---------------------------------------------------------
def _polys(g) -> list:
    """The polygons of any shapely result (empty, one, many, mixed)."""
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g] if g.area > EPS else []
    if isinstance(g, (MultiPolygon, GeometryCollection)):
        out = []
        for one in g.geoms:
            out += _polys(one)
        return out
    return []


def _union(gs):
    gs = [g for g in gs if g is not None and not g.is_empty]
    return unary_union(gs) if gs else Polygon()


def _hull(g):
    """Its outlines filled (a ring's hole, a frame's inside taken in)."""
    return _union([Polygon(p.exterior) for p in _polys(g)])


def frame_of(room) -> tuple:
    """(cx, cy, angle°, w, l): the room's smallest rectangle round it — its
    middle, its long side's direction, its length and its width."""
    r = room.minimum_rotated_rectangle
    if not isinstance(r, Polygon) or r.area < EPS:
        c = room.centroid
        return c.x, c.y, 0.0, 0.0, 0.0
    cs = list(r.exterior.coords)[:4]
    e0 = (cs[1][0] - cs[0][0], cs[1][1] - cs[0][1])
    e1 = (cs[2][0] - cs[1][0], cs[2][1] - cs[1][1])
    a, b = math.hypot(*e0), math.hypot(*e1)
    e = e0 if a >= b else e1
    ang = math.degrees(math.atan2(e[1], e[0]))
    # one of the four: the nearest to the plan's own axes (a room square
    # to the plot keeps x along its long side, never turned 180°)
    while ang > 90.0 + 1e-6:
        ang -= 180.0
    while ang <= -90.0 + 1e-6:
        ang += 180.0
    c = r.centroid
    return c.x, c.y, ang, max(a, b), min(a, b)


def _stepped(p, r: float, n: int = 3):
    """``p`` with each outer corner notched in ``n`` square steps, ``r`` deep
    in all (F4: «Stepped corners»); a corner flatter than 150°, or its sides
    too short, as it was (made smaller there)."""
    from shapely.geometry.polygon import orient
    n = max(1, int(n))
    out = []
    for q in _polys(p):
        q = orient(q, 1.0)
        pts = list(q.exterior.coords)[:-1]
        cut = []
        k = len(pts)
        for i, v in enumerate(pts):
            a, b = pts[i - 1], pts[(i + 1) % k]
            e1 = (a[0] - v[0], a[1] - v[1])
            e2 = (b[0] - v[0], b[1] - v[1])
            l1, l2 = math.hypot(*e1), math.hypot(*e2)
            if l1 < 1e-6 or l2 < 1e-6:
                continue
            # convex (counter-clockwise: the turn left) and not flat
            turn = (v[0] - a[0]) * (b[1] - v[1]) - (v[1] - a[1]) * (b[0] - v[0])
            cosang = (e1[0] * e2[0] + e1[1] * e2[1]) / (l1 * l2)
            if turn <= 0 or cosang < math.cos(math.radians(150)):
                continue
            rr = min(r, 0.45 * l1, 0.45 * l2)
            if rr < 0.01:
                continue
            u1 = (e1[0] / l1, e1[1] / l1)
            u2 = (e2[0] / l2, e2[1] / l2)
            st = rr / n
            for j in range(1, n + 1):
                s1, s2 = j * st, (n - j + 1) * st

                def at(x, y):
                    return (v[0] + u1[0] * x + u2[0] * y,
                            v[1] + u1[1] * x + u2[1] * y)
                cut.append(Polygon([at(0, 0), at(s1, 0), at(s1, s2),
                                    at(0, s2)]))
        out.append(q.difference(_union(cut)) if cut else q)
    return _union(out)


def _inset(p, d: float, corners: str = "sharp", r: float = 0.0,
           n: int = 3):
    """``p`` taken in by ``d``; its corners sharp, rounded, cut or in
    steps."""
    if corners == "steps" and r > 0:
        return _stepped(p.buffer(-d, join_style="mitre") if d else p, r, n)
    if corners == "round" and r > 0:
        return p.buffer(-d - r, join_style="mitre").buffer(
            r, quad_segs=ARC, join_style="round")
    if corners == "chamfer" and r > 0:
        return p.buffer(-d - r, join_style="mitre").buffer(
            r, join_style="bevel")
    return p.buffer(-d, join_style="mitre") if d else p


def _figure(kind: str, w: float, l: float):
    """A figure centred on the origin, ``w`` across (x) and ``l`` along (y)."""
    if kind == "diamond":
        return Polygon([(w / 2, 0), (0, l / 2), (-w / 2, 0), (0, -l / 2)])
    if kind in ("circle", "oval"):
        if kind == "circle":
            w = l = min(w, l)
        n = 4 * ARC * 2
        return Polygon([(w / 2 * math.cos(2 * math.pi * i / n),
                         l / 2 * math.sin(2 * math.pi * i / n))
                        for i in range(n)])
    return Polygon([(-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2),
                    (-w / 2, l / 2)])


def _star(n: int, ro: float, ri: float, turn: float = 0.0):
    pts = []
    for i in range(2 * n):
        a = math.radians(turn) + math.pi * i / n + math.pi / 2
        r = ro if i % 2 == 0 else ri
        pts.append((r * math.cos(a), r * math.sin(a)))
    return Polygon(pts)


def rose_steps(ro: dict) -> list:
    """[(its figure at the origin, its height off what it hangs from)…],
    the biggest first: down (relief) — a recess's up."""
    st, rad = ro.get("style", "rings"), float(ro.get("d", 0.8)) / 2
    n, h = int(ro.get("steps", 2)), float(ro.get("h", 0.03))
    pts = int(ro.get("n", 8))
    out = []
    for k in range(n):
        if st == "square":
            # each one turned 45° inside the one before, clear of its edge
            side = 2 * rad * (0.5 ** (k / 2)) * (0.9 ** k)
            g = affinity.rotate(_figure("rect", side, side), 45.0 * (k % 2),
                                origin=(0, 0))
        else:
            f = 1 - 0.65 * k / n
            if st == "star":
                g = _star(pts, rad * f, rad * f * 0.55, 180.0 / pts * k)
            else:
                g = _figure("circle", 2 * rad * f, 2 * rad * f)
        out.append((g, h * (k + 1) * (1 if st == "recess" else -1)))
    return out


def _place(g, fr, dx=0.0, dy=0.0, ang=0.0):
    """A figure drawn in the room's frame (origin: its middle, x along its
    long side) put in the plan."""
    cx, cy, a0, _w, _l = fr
    g = affinity.rotate(affinity.translate(
        affinity.rotate(g, ang, origin=(0, 0)), dx, dy), a0, origin=(0, 0))
    return affinity.translate(g, cx, cy)


def _cells(grid: dict, fr):
    """A grid's cells, in the room's frame."""
    _cx, _cy, _a, W, L = fr
    nx, ny = (max(1, int(v)) for v in grid.get("n", (3, 2)))
    b, m = float(grid.get("beam", 0.15)), float(grid.get("margin", 0.3))
    w = (W - 2 * m - (nx - 1) * b) / nx
    ln = (L - 2 * m - (ny - 1) * b) / ny
    if w <= 0.02 or ln <= 0.02:
        return Polygon()
    out = []
    for i in range(nx):
        for j in range(ny):
            x0 = -W / 2 + m + i * (w + b)
            y0 = -L / 2 + m + j * (ln + b)
            out.append(Polygon([(x0, y0), (x0 + w, y0), (x0 + w, y0 + ln),
                                (x0, y0 + ln)]))
    return _union(out)


#: m: a figure kept this far from the border steps and the walls
FIT_GAP = 0.05
#: a figure shrunk to fit no smaller than this: less, it is left out
FIT_MIN = 0.25


def _fit(g, avail, fr):
    """A figure (islands) kept in the field free for it — never across a
    border step or a wall (a small room, an L: it was cut there and its
    cove ran under the step — open): moved to the field's middle and made
    smaller, in silence. Too small: none."""
    if avail is None:
        return g
    from shapely.ops import polylabel
    a = avail.buffer(-FIT_GAP, join_style="mitre")
    if a.is_empty or g.is_empty:
        return Polygon()
    if a.buffer(1e-9).contains(g):
        return g
    big = max(_polys(a), key=lambda p: p.area)
    mid = polylabel(big, 0.005)
    g = affinity.translate(g, mid.x - fr[0], mid.y - fr[1])
    lo, hi = 0.0, 1.0
    for _ in range(16):
        s = (lo + hi) / 2
        if a.buffer(1e-9).contains(affinity.scale(g, s, s,
                                                  origin=(mid.x, mid.y))):
            lo = s
        else:
            hi = s
    if lo < FIT_MIN:
        return Polygon()
    return affinity.scale(g, lo, lo, origin=(mid.x, mid.y))


def region(lv: dict, room, fr=None, avail=None) -> Polygon:
    """Where a level hangs, in plan (inside the room) — an island inside
    ``avail`` (``_fit``)."""
    fr = fr or frame_of(room)
    corners, r = lv.get("corners", "sharp"), float(lv.get("r", 0.0))
    ns = int(lv.get("ns", 3))
    if lv.get("shape", "ring") == "ring":
        a = float(lv.get("inset", 0.0))
        out = _inset(room, a, corners, r, ns) if a else room
        w = lv.get("width")
        if w is not None:
            out = out.difference(_inset(room, a + float(w), corners, r, ns))
        f = lv.get("frame")
        if f:
            out = out.difference(out.buffer(-float(f), join_style="mitre"))
        return out.intersection(room)
    if lv.get("grid"):
        base = _cells(lv["grid"], fr)
        every = [(0.0, 0.0, 0.0)]
    else:
        if lv.get("figure") == "drawn" and lv.get("rings"):
            rs = lv["rings"]
            base = Polygon(rs[0], rs[1:]).buffer(0)
            sc = float(lv.get("sc", 1.0))
            if abs(sc - 1.0) > 1e-9:          # (about its own middle)
                c = _drawn_box(lv)
                base = affinity.scale(base, sc, sc, origin=(c[0], c[1]))
            if base.is_empty or base.area < 1e-4:
                return Polygon()
        else:
            if lv.get("fit") is not None:
                fit = float(lv["fit"])
                w, ln = fr[3] - 2 * fit, fr[4] - 2 * fit
            else:
                w, ln = float(lv.get("w", 1.0)), float(
                    lv.get("l", lv.get("w", 1.0)))
            if w <= 0.02 or ln <= 0.02:
                return Polygon()
            base = _figure(lv.get("figure", "rect"), w, ln)
        if corners == "steps" and r > 0:
            base = _stepped(base, r, ns)
        elif corners != "sharp" and r > 0:
            base = _inset(base, 0.0, corners, r) if corners == "chamfer" \
                else base.buffer(-r, join_style="mitre").buffer(
                    r, quad_segs=ARC)
        f = lv.get("frame")
        if f:                           # each copy its own frame, then united
            base = base.difference(base.buffer(-float(f), join_style="mitre"))
        at = lv.get("at", (0.0, 0.0))
        every = [(at[0], at[1], float(lv.get("angle", 0.0)))]
        every += [tuple(k) for k in lv.get("copies", ())]
    out = _union([_place(base, fr, dx, dy, ang) for dx, dy, ang in every])
    return _fit(out, avail, fr).intersection(room)


def _strip(reg, at: float, w: float, outer: bool = False):
    """A band ``w`` wide, ``at`` in from every edge of ``reg`` — ``outer``:
    from its outer edge only (an inlay in a ring runs round the room, it is
    not doubled along the ring's inner edge)."""
    reg0 = reg
    if outer:
        reg = _hull(reg)
    a = reg.buffer(-at, join_style="mitre") if at else reg
    got = a.difference(a.buffer(-w, join_style="mitre")).intersection(reg)
    return got.intersection(reg0) if outer else got


def _stripes(reg, w: float, joint: float, angle: float, fr):
    """The joints of boards ``w`` wide laid at ``angle`` (degrees, in the
    room's frame) over ``reg``: thin bands, ``joint`` wide."""
    minx, miny, maxx, maxy = reg.bounds
    half = math.hypot(maxx - minx, maxy - miny) + w
    out = []
    k = -half
    while k <= half:
        out.append(Polygon([(-half, k - joint / 2), (half, k - joint / 2),
                            (half, k + joint / 2), (-half, k + joint / 2)]))
        k += w
    c = reg.centroid
    g = _place(_union(out), (c.x, c.y, fr[2], 0, 0), 0, 0, angle)
    # none along the very edge: a joint there would be a sliver
    return g.intersection(reg.buffer(-w / 3, join_style="mitre"))


# ---- the field ---------------------------------------------------------------
def _room(spec: dict):
    holes = [h for h in spec.get("holes") or () if len(h) >= 3]
    return Polygon(spec["outline"], holes).buffer(0)


def field(spec: dict) -> tuple:
    """(pieces, room, info): pieces [(polygon, z, mat, side, level)…] — what
    is seen from below — and per level its region and its height."""
    room = _room(spec)
    fr = frame_of(room)
    top = float(spec["top"])
    plane = spec.get("mat", "gypsum")
    pieces = [(room, top, plane, plane, -1)]
    info = []

    def paint(reg, z, mat, side, who):
        nonlocal pieces
        if reg.is_empty:
            return
        kept = []
        for p, pz, pm, ps, pw in pieces:
            for q in _polys(p.difference(reg)):
                kept.append((q, pz, pm, ps, pw))
        pieces = kept + [(q, z, mat, side, who) for q in _polys(reg)]

    avail = room        # the field free for figures: inside the borders
    for i, lv in enumerate(spec.get("levels", ())):
        reg = region(lv, room, fr, avail)
        z = top - float(lv.get("drop", 0.0))
        mat = lv.get("mat", plane)
        side = lv.get("side", mat)
        paint(reg, z, mat, side, i)
        info.append({"region": reg, "z": z, "mat": mat, "side": side})
        if lv.get("shape", "ring") == "ring" and lv.get("width") is not None:
            avail = avail.difference(reg)     # (a border ring: out)

    # the details, each over what is seen of its level now
    for i, lv in enumerate(spec.get("levels", ())):
        seen = _union([p for p, _z, _m, _s, w in pieces if w == i])
        if seen.is_empty:
            continue
        z, side = info[i]["z"], info[i]["side"]
        reg = info[i]["region"]
        b = lv.get("band")
        if b:
            paint(_strip(reg, 0.0, float(b[0])).intersection(seen), z,
                  b[1], side, i)
        bd = lv.get("boards")
        if bd:
            j = _stripes(seen, float(bd["w"]), float(bd.get("joint", 0.004)),
                         float(bd.get("angle", 0.0)), fr)
            paint(j, z + float(bd.get("depth", JOINT_UP)), info[i]["mat"],
                  info[i]["side"], i)
        for s in lv.get("inlays", ()):
            paint(_strip(reg, float(s["at"]), float(s["w"]),
                         outer=True).intersection(seen), z + GROOVE,
                  s["mat"], s["mat"], i)

    # the rosettes and recesses: on what is over their middle, inside it
    for ro in spec.get("roses", ()):
        at = ro.get("at") or (0.0, 0.0)
        c = _place(Point(float(at[0]), float(at[1])), fr)
        under = [(pz, pw) for p, pz, *_r, pw in pieces
                 if pw >= -1 and p.covers(c)]
        if not under:
            continue
        z0, w = under[0]
        base = _union([p for p, *_r, pw in pieces if pw == w]) \
            .buffer(-0.02, join_style="mitre")
        for g, dz in rose_steps(ro):
            z = min(z0 + dz, top)
            if abs(z - z0) < 1e-4:
                break                   # (a recess at the ceiling plane)
            reg = _place(g, fr, float(at[0]), float(at[1])) \
                .intersection(base)
            paint(reg, z, ro.get("mat", "gypsum"), ro.get("mat", "gypsum"),
                  ROSE)
            base = reg.buffer(-0.01, join_style="mitre")

    # the curtain pocket: a slot up to the ceiling plane along its sides
    pk = spec.get("pocket")
    if pk and pk.get("lines"):
        w = float(pk.get("w", 0.18))
        slot = _union([LineString(ln).buffer(w, cap_style="flat",
                                             join_style="mitre")
                       for ln in pk["lines"] if len(ln) >= 2])
        # its inner corners rounded: a corner curtain turns there in a bend
        # (21/12: it cut the corner, under the drop)
        slot = slot.buffer(POCKET_BEND, quad_segs=ARC).buffer(
            -POCKET_BEND, quad_segs=ARC)
        paint(slot.intersection(room), top, plane, plane, POCKET)

    for sp in spec.get("spots", ()):
        d = float(sp.get("d", 0.08))
        for x, y in spot_points(sp, info, room, spec, fr):
            under = [(pz, pw) for p, pz, *_r, pw in pieces
                     if p.covers(Point(x, y))]
            if not under:
                continue
            z, w = under[0]
            if w < -1:
                continue                # (on a rosette, in the pocket)
            # whole on its level, clear of its edge — and of its cove (a
            # spot in a cove's lip, 20/12: a hole there); else none
            lvs = spec.get("levels", ())
            cv = lvs[w].get("cove") if 0 <= w < len(lvs) else None
            clear = d / 2 + 0.012 + 0.03 + (float(cv.get("c", 0.15))
                                             if cv else 0.0)
            seen = _union([p for p, *_r, pw in pieces if pw == w])
            if not seen.buffer(-clear).contains(Point(x, y)):
                continue
            lens = Point(x, y).buffer(d / 2, quad_segs=4)
            trim = Point(x, y).buffer(d / 2 + 0.012, quad_segs=4)
            paint(trim.difference(lens), z - TRIM, "trim", "trim", -2)
            paint(lens, z + SPOT_UP, "spot", "trim", -2)
    return pieces, room, info


def spot_points(sp: dict, info: list, room, spec: dict, fr) -> list:
    if sp.get("at"):
        return [tuple(p) for p in sp["at"]]
    k = sp.get("level")
    reg = info[k]["region"] if k is not None and 0 <= k < len(info) \
        else room
    if sp.get("every"):                 # along a ring's middle
        lv = spec["levels"][k] if k is not None and 0 <= k < len(info) \
            else {}
        a = float(lv.get("inset", 0.0))
        w = lv.get("width")
        mid = room.buffer(-(a + (float(w) / 2 if w else 0.4)),
                          join_style="mitre")
        out = []
        for p in _polys(mid):
            ring = LineString(p.exterior.coords)
            n = max(int(round(ring.length / float(sp["every"]))), 1)
            for i in range(n):
                q = ring.interpolate(ring.length * (i + 0.5) / n)
                if reg.covers(q):
                    out.append((q.x, q.y))
        return out
    hull = _hull(reg)
    m = float(sp.get("margin", 0.5))
    inner = hull.buffer(-m, join_style="mitre")
    if inner.is_empty:
        return []
    cx, cy, a0, _w, _l = fr
    local = affinity.rotate(affinity.translate(inner, -cx, -cy), -a0,
                            origin=(0, 0))
    nx, ny = sp.get("grid", (2, 2))
    x0, y0, x1, y1 = local.bounds
    out = []
    for i in range(nx):
        for j in range(ny):
            x = x0 + (x1 - x0) * (i / (nx - 1) if nx > 1 else 0.5)
            y = y0 + (y1 - y0) * (j / (ny - 1) if ny > 1 else 0.5)
            q = _place(Point(x, y), fr)
            if reg.covers(q):
                out.append((q.x, q.y))
    return out


# ---- faces ---------------------------------------------------------------------
def _ring_pts(coords, z, ccw: bool) -> list:
    pts = list(coords)[:-1]
    s = sum(pts[i][0] * pts[(i + 1) % len(pts)][1]
            - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if (s > 0) != ccw:
        pts.reverse()
    return [(x, y, z) for x, y in pts]


def flat(p: Polygon, z: float, mat: str, up: bool = False) -> dict:
    """A face of plan polygon ``p`` at ``z``, looking down (or up)."""
    return {"loop": _ring_pts(p.exterior.coords, z, up),
            "holes": [_ring_pts(h.coords, z, not up) for h in p.interiors],
            "mat": mat, "up": up}


def upright(a, b, z0: float, z1: float, toward, mat: str) -> dict | None:
    """The upright face over segment a→b, from z0 to z1, looking to the side
    ``toward`` (a point in plan) lies."""
    if z1 - z0 < 1e-5:
        return None
    nx, ny = b[1] - a[1], -(b[0] - a[0])            # right of a→b
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    if nx * (toward[0] - mx) + ny * (toward[1] - my) < 0:
        a, b = b, a
    return {"loop": [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1),
                     (a[0], a[1], z1)], "holes": [], "mat": mat}


def _segments(lines) -> list:
    out = []
    geoms = getattr(lines, "geoms", [lines])
    for g in geoms:
        if isinstance(g, LineString):
            cs = list(g.coords)
            out += [(cs[i], cs[i + 1]) for i in range(len(cs) - 1)
                    if math.dist(cs[i], cs[i + 1]) > 1e-5]
        elif hasattr(g, "geoms"):
            out += _segments(g)
    return out


def _side(pieces, x, y):
    for k, (p, *_r) in enumerate(pieces):
        if p.covers(Point(x, y)):
            return k
    return None


def _snap(g):
    """On a 1 µm grid: two boundaries a hair apart (1e-12, shapely's
    arithmetic) become ONE — noded together, one riser (20/12: a step half
    over a ring was raised whole from the island under the other half)."""
    return set_precision(g, GRID)


def _chains(segs: list) -> list:
    """Segments (a, b, room) joined end to start: [(points, closed, the
    least room of its segments)…] — a straight run one segment."""
    def key(p):
        return (round(p[0], 5), round(p[1], 5))
    starts = {}
    for k, (a, _b, _r) in enumerate(segs):
        starts.setdefault(key(a), []).append(k)
    ends = {key(b) for _a, b, _r in segs}
    used, out = set(), []
    # open runs first (from a point no segment ends at), then the loops
    for k0 in sorted(range(len(segs)), key=lambda k: key(segs[k][0]) in ends):
        if k0 in used:
            continue
        used.add(k0)
        a, b, r = segs[k0]
        pts, rooms = [a, b], [r]
        while True:
            nxt = next((k for k in starts.get(key(pts[-1]), ())
                        if k not in used), None)
            if nxt is None:
                break
            used.add(nxt)
            pts.append(segs[nxt][1])
            rooms.append(segs[nxt][2])
        closed = len(pts) > 3 and key(pts[0]) == key(pts[-1])
        if closed:
            pts.pop()
        keep = []                   # one point per corner
        n = len(pts)
        for j, p in enumerate(pts):
            if (j == 0 or j == n - 1) and not closed:
                keep.append(p)
                continue
            q0, q1 = pts[j - 1], pts[(j + 1) % n]
            cr = (p[0] - q0[0]) * (q1[1] - p[1]) - (p[1] - q0[1]) \
                * (q1[0] - p[0])
            dt = (p[0] - q0[0]) * (q1[0] - p[0]) + (p[1] - q0[1]) \
                * (q1[1] - p[1])
            if abs(cr) > 1e-9 or dt < 0:
                keep.append(p)
        rs = [x for x in rooms if x is not None]
        if len(keep) >= (3 if closed else 2):
            out.append((keep, closed, min(rs) if rs else None))
    return out


def _sweep(pts, closed: bool, outline: list, zb: float, off: float,
           mat: str) -> list:
    """Faces of ``outline`` (u out, v up) swept along ``pts`` on its left,
    ``off`` from it, its foot at ``zb``; an open run's ends capped."""
    n = len(pts)
    d = []
    for i in range(n if closed else n - 1):
        a, b = pts[i], pts[(i + 1) % n]
        ln = math.dist(a, b)
        d.append(((b[0] - a[0]) / ln, (b[1] - a[1]) / ln) if ln > 1e-9
                 else (1.0, 0.0))
    secs = []
    for i in range(n):
        if closed:
            d0, d1 = d[i - 1], d[i]
        else:
            d0 = d[i - 1] if i > 0 else d[0]
            d1 = d[i] if i < n - 1 else d[-1]
        n0, n1 = (-d0[1], d0[0]), (-d1[1], d1[0])
        m = (n0[0] + n1[0], n0[1] + n1[1])
        ln = math.hypot(*m)
        if ln < 1e-9:
            m = n1
        else:
            m = (m[0] / ln, m[1] / ln)
            k = 1.0 / max(m[0] * n0[0] + m[1] * n0[1], 1.0 / MITRE_MAX)
            m = (m[0] * k, m[1] * k)
        p = pts[i]
        secs.append([(p[0] + m[0] * (off + u), p[1] + m[1] * (off + u),
                      zb + v) for u, v in outline])
    out = []
    k = len(outline)
    for i in range(n if closed else n - 1):
        A, B = secs[i], secs[(i + 1) % n]
        for j in range(k):
            jj = (j + 1) % k
            out.append({"loop": [A[j], A[jj], B[jj], B[j]], "holes": [],
                        "mat": mat, "curve": True})
    if not closed:
        out.append({"loop": list(reversed(secs[0])), "holes": [],
                    "mat": mat})
        out.append({"loop": list(secs[-1]), "holes": [], "mat": mat})
    return out


def _crown(cr: dict, runs: list, zf: float) -> list:
    """A level's crown along its runs (a, b, toward, the room for it:
    its step's height — None, a wall's): in each inner corner, under the
    face at ``zf``. Fitted to a smaller step (made smaller whole)."""
    outline = [tuple(p) for p in cr.get("outline") or ()]
    if len(outline) < 3:
        return []
    hgt = max(v for _u, v in outline)
    segs = []
    for a, b, to, room in runs:
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if -(b[1] - a[1]) * (to[0] - mx) + (b[0] - a[0]) * (to[1] - my) < 0:
            a, b = b, a                 # its side on the left
        segs.append((a, b, room))
    out = []
    for pts, closed, room in _chains(segs):
        s = 1.0 if room is None else min(1.0, (room - 2 * CROWN_GAP) / hgt)
        if hgt * s < CROWN_MIN:
            continue
        ol = [(u * s, v * s) for u, v in outline]
        got = _sweep(pts, closed, ol, zf - CROWN_GAP - hgt * s,
                     CROWN_GAP, cr.get("mat", "gypsum"))
        if got:                         # (its length, for the quantities)
            ring = list(pts) + ([pts[0]] if closed else [])
            got[0]["crown"] = (str(cr.get("key", "")), sum(
                math.dist(a[:2], b[:2]) for a, b in zip(ring, ring[1:])))
        out += got
    return out


def faces(spec: dict) -> list:
    pieces, room, info = field(spec)
    pieces = [(q, z, m, s, w) for p, z, m, s, w in pieces
              for q in _polys(_snap(p))]
    out = [flat(p, z, m) for p, z, m, _s, _w in pieces]

    # the coves: per level, the strip of it along its higher neighbours
    coves = []          # (strip, z_lip, z_gap, level, neighbour, …)
    for i, lv in enumerate(spec.get("levels", ())):
        cv = lv.get("cove")
        if not cv:
            continue
        zl = info[i]["z"]
        # what is SEEN of it: a whole-room drop with a round recess cut in
        # it has the recess as its inside (its region alone is the room)
        reg = _union([p for p, *_r, pw in pieces if pw == i])
        if reg.is_empty:
            continue
        hull = _hull(reg)
        zone = hull.difference(reg) if cv.get("side", "inner") == "inner" \
            else room.difference(hull)
        c, t = float(cv.get("c", 0.15)), float(cv.get("t", 0.05))

        def touching(w):
            """The parts of level ``w`` in the zone that touch this level
            (the plane between the wall and a frame is no neighbour of the
            middle's cove)."""
            return _union([q for q in _polys(_union(
                [p for p, *_r, pw in pieces if pw == w]).intersection(zone))
                if q.distance(reg) < 1e-4])
        levels = sorted({pw for *_r, pw in pieces if pw >= -1 and pw != i})
        # the neighbours by level (the plane: -1), their details in them
        for w in levels:
            zw = info[w]["z"] if w >= 0 else float(spec["top"])
            mw = info[w]["mat"] if w >= 0 else spec.get("mat", "gypsum")
            if zw <= zl + t + 1e-4:
                continue
            near = touching(w)
            if near.is_empty:
                continue
            # …and the strip stops ``c`` short of any OTHER neighbour (a
            # figure across a ring and the plane: the strip ran under the
            # ring's step — open; 20/12, a small room): closed there by
            # its back riser, the edge beyond runs up whole
            other = _union([touching(v) for v in levels if v != w])
            strip = reg.intersection(near.buffer(c, join_style="mitre")) \
                .difference(near)
            if not other.is_empty:
                strip = strip.difference(other.buffer(c, join_style="mitre"))
            for s in _polys(_snap(strip)):
                coves.append((s, zl + t, zw, i, near, mw, info[i]["side"],
                              cv.get("led", 0.012)))
    cove_lines = [(s, near, zlip, i) for s, zlip, _g, i, near, *_r in coves]

    # risers, along every boundary noded once (the coves' strips too: a
    # step is the lip's only where the strip is)
    lines = _snap(unary_union([p.boundary for p, *_r in pieces]
                              + [s.boundary for s, *_r in coves]))
    lvs = spec.get("levels", ())
    want = {i: lv["crown"] for i, lv in enumerate(lvs) if lv.get("crown")}
    crowns = {}             # (level, z of the face over it): [run…]
    done = set()            # (a boundary met twice a hair apart: ONE riser —
    #                         two in one plane flicker)
    for a, b in _segments(lines):
        key = frozenset(((round(a[0], 5), round(a[1], 5)),
                         (round(b[0], 5), round(b[1], 5))))
        if key in done:
            continue
        done.add(key)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        ox, oy = -dy / n * 1e-4, dx / n * 1e-4
        k0 = _side(pieces, mx + ox, my + oy)
        k1 = _side(pieces, mx - ox, my - oy)
        if k0 is None or k1 is None:    # along a wall: a crown there?
            k = k1 if k0 is None else k0
            pw = pieces[k][4]
            if pw in want and want[pw].get("on") != "step" \
                    and abs(pieces[k][1] - info[pw]["z"]) < 1e-6:
                inner = (mx - ox, my - oy) if k0 is None else (mx + ox,
                                                               my + oy)
                crowns.setdefault((pw, round(pieces[k][1], 6)), []).append(
                    (a, b, inner, None))
            continue
        lo, hi = (k0, k1) if pieces[k0][1] < pieces[k1][1] else (k1, k0)
        z0, z1 = pieces[lo][1], pieces[hi][1]
        to = (mx + ox, my + oy) if hi == k0 else (mx - ox, my - oy)
        mid = Point(mx, my)
        for s, near, zlip, i in cove_lines:
            # the cove's OWN level, ON the cove's edge (its middle), along
            # its strip: another level's step, or a segment only touching
            # it at an end, keeps its full height (20/12: a diamond's hole
            # was cut short)
            if pieces[lo][4] == i and near.boundary.distance(mid) < 1e-5 \
                    and s.distance(mid) < 1e-5 and z0 < zlip < z1:
                z1 = zlip               # the cove's lip only
                break
        f = upright(a, b, z0, z1, to, pieces[lo][3])
        if f:
            out.append(f)
        lw, hw = pieces[lo][4], pieces[hi][4]
        if lw in want and want[lw].get("on") != "walls" and hw != lw \
                and hw >= -1 and abs(z0 - info[lw]["z"]) < 1e-6 \
                and abs(z1 - (info[hw]["z"] if hw >= 0
                              else float(spec["top"]))) < 1e-6:
            crowns.setdefault((lw, round(z1, 6)), []).append(
                (a, b, to, z1 - z0))
    for (i, zf), runs in crowns.items():
        out += _crown(want[i], runs, zf)

    for s, zlip, zgap, _i, near, gap_mat, side, led in coves:
        out.append(flat(s, zgap, gap_mat))              # the gap's ceiling
        lit = s.intersection(near.buffer(0.02 + led, join_style="mitre")
                             .difference(near.buffer(0.02, join_style="mitre")))
        for p in _polys(s.difference(lit)):
            out.append(flat(p, zlip, side, up=True))    # the lip's top
        for p in _polys(lit):
            out.append(flat(p, zlip, "led", up=True))
        # its back: its edges off the neighbour — whole (cut 0.1 mm short
        # by a buffer before, 20/12: a hair of sky at each end)
        for a, b in _segments(s.boundary):
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            if near.distance(Point(mx, my)) < 1e-6:
                continue
            # looking into the strip (the gap)
            dx, dy = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dx, dy)
            o = (mx - dy / n * 1e-3, my + dx / n * 1e-3)
            to = o if s.covers(Point(o)) else (mx + dy / n * 1e-3,
                                                my - dx / n * 1e-3)
            if not room.buffer(-1e-4).contains(Point(mx, my)):
                continue                # against a wall
            f = upright(a, b, zlip, zgap, to, side)
            if f:
                out.append(f)
    return out


# ---- the element (F1) -----------------------------------------------------------
_MAT_KEYS = tuple(MATS)
_NUM = {                    # key: (lo, hi)
    "inset": (0.0, 20.0), "width": (0.02, 20.0), "drop": (0.0, 1.5),
    "w": (0.05, 50.0), "l": (0.05, 50.0), "fit": (-5.0, 20.0),
    "angle": (-360.0, 360.0), "frame": (0.02, 10.0), "r": (0.0, 5.0)}


def _num(v, lo, hi, dv=None):
    try:
        return min(max(float(v), lo), hi)
    except (TypeError, ValueError):
        return dv


def _mat(v, dv="gypsum") -> str:
    return v if v in _MAT_KEYS else dv


def _clean_level(lv) -> dict | None:
    if not isinstance(lv, dict):
        return None
    shape = "island" if lv.get("shape") == "island" else "ring"
    out = {"shape": shape, "drop": _num(lv.get("drop"), 0.0, 1.5, 0.1),
           "mat": _mat(lv.get("mat"))}
    out["side"] = _mat(lv.get("side"), out["mat"])
    for k in ("inset", "w", "l", "fit", "angle", "frame", "r"):
        if lv.get(k) is not None:
            v = _num(lv[k], *_NUM[k])
            if v is not None:
                out[k] = v
    if shape == "ring":
        out.setdefault("inset", 0.0)
        out["width"] = None if lv.get("width") is None else \
            _num(lv["width"], *_NUM["width"], 0.5)
    else:
        if lv.get("figure") in ("rect", "diamond", "circle", "oval"):
            out["figure"] = lv["figure"]
        rs = _clean_rings(lv.get("rings")) if lv.get("figure") == "drawn" \
            else None
        if rs:
            out["figure"], out["rings"] = "drawn", rs
            out["sc"] = _num(lv.get("sc"), 0.05, 20.0, 1.0)
            for k in ("fit", "w", "l"):
                out.pop(k, None)
        at = lv.get("at")
        if isinstance(at, (list, tuple)) and len(at) == 2:
            out["at"] = [_num(at[0], -50, 50, 0.0), _num(at[1], -50, 50, 0.0)]
        cps = [c for c in lv.get("copies") or ()
               if isinstance(c, (list, tuple)) and len(c) == 3][:12]
        if cps:
            out["copies"] = [[_num(a, -50, 50, 0.0), _num(b, -50, 50, 0.0),
                              _num(g, -360, 360, 0.0)] for a, b, g in cps]
        g = lv.get("grid")
        if isinstance(g, dict):
            n = g.get("n") or (3, 2)
            out["grid"] = {"n": [int(_num(n[0], 1, 12, 3)),
                                 int(_num(n[1], 1, 12, 2))],
                           "beam": _num(g.get("beam"), 0.03, 2.0, 0.15),
                           "margin": _num(g.get("margin"), 0.0, 10.0, 0.3)}
        if "w" not in out and "fit" not in out and "grid" not in out \
                and out.get("figure") != "drawn":
            out["fit"] = 0.6
    if lv.get("corners") in ("round", "chamfer", "steps"):
        out["corners"] = lv["corners"]
        if lv["corners"] == "steps":
            out["ns"] = int(_num(lv.get("ns"), 1, 8, 3))
    b = lv.get("band")
    if isinstance(b, (list, tuple)) and len(b) == 2:
        out["band"] = [_num(b[0], 0.005, 2.0, 0.1), _mat(b[1])]
    ins = [s for s in lv.get("inlays") or () if isinstance(s, dict)][:6]
    if ins:
        out["inlays"] = [{"at": _num(s.get("at"), 0.0, 20.0, 0.05),
                          "w": _num(s.get("w"), 0.003, 0.5, 0.02),
                          "mat": _mat(s.get("mat"), "gold")} for s in ins]
    bd = lv.get("boards")
    if isinstance(bd, dict):
        out["boards"] = {"w": _num(bd.get("w"), 0.03, 2.0, 0.15),
                         "joint": _num(bd.get("joint"), 0.001, 0.2, 0.006),
                         "angle": _num(bd.get("angle"), -360, 360, 0.0),
                         "depth": _num(bd.get("depth"), 0.001, 0.1,
                                       JOINT_UP)}
    cv = lv.get("cove")
    if isinstance(cv, dict):
        out["cove"] = {"side": "outer" if cv.get("side") == "outer"
                       else "inner",
                       "c": _num(cv.get("c"), 0.03, 1.0, 0.14),
                       "t": _num(cv.get("t"), 0.01, 0.5, 0.05),
                       "led": _num(cv.get("led"), 0.003, 0.1, 0.012)}
    cr = lv.get("crown")
    if isinstance(cr, dict) and isinstance(cr.get("key"), str):
        # its outline kept in the record: the Lite (no mouldings' library)
        # builds a Pro file's crowns too
        ol = crown_outline(cr["key"]) or [
            p for p in cr.get("outline") or ()
            if isinstance(p, (list, tuple)) and len(p) == 2][:200]
        if len(ol) >= 3:
            out["crown"] = {"key": cr["key"][:40], "mat": _mat(cr.get("mat")),
                            "on": cr.get("on") if cr.get("on") in
                            ("step", "walls") else "both",
                            "outline": [[round(_num(u, -1, 1, 0.0), 5),
                                         round(_num(v, -1, 1, 0.0), 5)]
                                        for u, v in ol]}
    return out


def _clean_rings(rs) -> list | None:
    """A drawn figure's rings as kept (0.1 mm) — None: not a figure."""
    if not isinstance(rs, (list, tuple)):
        return None
    out = []
    for r in rs[:40]:
        if not isinstance(r, (list, tuple)):
            continue
        pts = [[round(_num(p[0], -500, 500, 0.0), 4),
                round(_num(p[1], -500, 500, 0.0), 4)]
               for p in r[:2000] if isinstance(p, (list, tuple))
               and len(p) >= 2]
        if len(pts) >= 3:
            out.append(pts)
    if not out:
        return None
    try:
        if Polygon(out[0], out[1:]).buffer(0).area < 1e-4:
            return None
    except Exception:  # noqa: BLE001 — not a figure
        return None
    return out


def clean_spec(spec) -> dict | None:
    """A spec as kept: every value in range, nothing unknown — None: none
    to build."""
    if not isinstance(spec, dict):
        return None
    lvs = [x for x in (_clean_level(lv) for lv in spec.get("levels") or ())
           if x is not None][:12]
    if not lvs:
        return None
    out = {"mat": _mat(spec.get("mat")), "levels": lvs}
    sps = []
    for sp in [s for s in spec.get("spots") or () if isinstance(s, dict)][:4]:
        one = {"d": _num(sp.get("d"), 0.03, 0.4, 0.08)}
        if sp.get("at"):
            one["at"] = [[_num(p[0], -1e5, 1e5, 0.0),
                          _num(p[1], -1e5, 1e5, 0.0)]
                         for p in sp["at"][:64]
                         if isinstance(p, (list, tuple)) and len(p) == 2]
        else:
            k = sp.get("level")
            one["level"] = int(k) if isinstance(k, int) and \
                0 <= k < len(lvs) else 0
            if sp.get("every"):
                one["every"] = _num(sp["every"], 0.3, 10.0, 1.2)
            else:
                g = sp.get("grid") or (2, 2)
                one["grid"] = [int(_num(g[0], 1, 12, 2)),
                               int(_num(g[1], 1, 12, 2))]
                one["margin"] = _num(sp.get("margin"), 0.0, 10.0, 0.5)
        sps.append(one)
    if sps:
        out["spots"] = sps
    ros = []
    for ro in [r for r in spec.get("roses") or () if isinstance(r, dict)][:4]:
        st = ro.get("style") if ro.get("style") in ROSE_STYLES else "rings"
        one = {"style": st, "d": _num(ro.get("d"), 0.2, 4.0, 0.8),
               "steps": int(_num(ro.get("steps"), 1, 4, 2)),
               "h": _num(ro.get("h"), 0.005, 0.2, 0.03),
               "mat": _mat(ro.get("mat"))}
        if st == "star":
            one["n"] = int(_num(ro.get("n"), 4, 16, 8))
        at = ro.get("at")
        if isinstance(at, (list, tuple)) and len(at) == 2:
            one["at"] = [_num(at[0], -50, 50, 0.0), _num(at[1], -50, 50, 0.0)]
        ros.append(one)
    if ros:
        out["roses"] = ros
    pk = spec.get("pocket")
    if isinstance(pk, dict):
        out["pocket"] = {"w": _num(pk.get("w"), 0.06, 0.6, 0.18),
                         "on": "all" if pk.get("on") == "all"
                         else "windows"}
        lines = [[[_num(p[0], -1e5, 1e5, 0.0), _num(p[1], -1e5, 1e5, 0.0)]
                  for p in ln if isinstance(p, (list, tuple)) and len(p) >= 2]
                 for ln in pk.get("lines") or () if isinstance(ln, (list,
                                                                     tuple))]
        lines = [ln for ln in lines if len(ln) >= 2][:64]
        if lines:
            out["pocket"]["lines"] = lines
    return out


def why_not(e: dict) -> str | None:
    if len(e.get("seed") or []) < 2 and not e.get("rings"):
        return "No room for a ceiling"
    if clean_spec(e.get("spec")) is None:
        return "A ceiling with no levels"
    return None


def rings_of(poly) -> list:
    """A room's outline and its islands (rounded to 0.1 mm)."""
    return [[[round(x, 4), round(y, 4)] for x, y in
             list(r.coords)[:-1]] for r in [poly.exterior, *poly.interiors]]


def room_poly(e: dict, doc: dict):
    """The room it is in — found again from the walls (``spaces``) — or the
    outline it last had; None: neither."""
    try:
        from . import spaces as SP
        seed = e.get("seed") or ()
        if len(seed) >= 2:
            q = Point(float(seed[0]), float(seed[1]))
            for r in SP.of_level(doc, e.get("level")):
                if r["poly"].contains(q):
                    return r["poly"]
    except Exception:  # noqa: BLE001 — its outline kept, then
        pass
    rs = [r for r in e.get("rings") or () if len(r) >= 3]
    if not rs:
        return None
    p = Polygon(rs[0], rs[1:]).buffer(0)
    return p if isinstance(p, Polygon) and p.area > EPS else None


def top_of(e: dict, doc: dict, li: dict, poly) -> float:
    """Where it hangs from: the slab over the level — or a plain ceiling
    drawn over that room, lower — 1 mm under it."""
    top = float(li["under"])
    q = poly.representative_point()
    for s in doc.get("structure") or []:
        if s.get("type") == "slab" and s.get("ceiling") \
                and s.get("level") == e.get("level") \
                and len(s.get("corners") or ()) >= 3:
            try:
                z = float(li["z0"]) + float(s.get("ch", 2.60))
                if z < top and Polygon([c[:2] for c in s["corners"]]) \
                        .buffer(0.02).contains(q):
                    top = z
            except (TypeError, ValueError):
                continue
    return top - TOP_GAP


def spec_at(e: dict, doc: dict, info: dict) -> dict | None:
    """The spec ready to build, in its room, at its height — None: nowhere
    to build it."""
    li = info.get(e.get("level"))
    spec = clean_spec(e.get("spec"))
    if li is None or spec is None:
        return None
    poly = room_poly(e, doc)
    if poly is None:
        return None
    if spec.get("pocket"):
        spec["pocket"] = dict(spec["pocket"], lines=pocket_lines(
            e, doc, poly, spec["pocket"].get("on", "windows")))
    return dict(spec, outline=list(poly.exterior.coords)[:-1],
                holes=[list(h.coords)[:-1] for h in poly.interiors],
                top=top_of(e, doc, li, poly))


def pocket_lines(e: dict, doc: dict, poly, on: str = "windows") -> list:
    """The room's sides a curtain pocket runs along: every one, or those
    with a window (a glass door out) or a curtain on them."""
    sides = [(a, b) for ring in [poly.exterior]
             for a, b in zip(list(ring.coords)[:-1], list(ring.coords)[1:])
             if math.dist(a, b) > 0.05]
    if on == "all":
        return [[list(a), list(b)] for a, b in sides]
    at = []
    try:
        from . import interior as IN
        lid = e.get("level")
        walls = {w["id"]: w for w in doc.get("walls") or ()
                 if w.get("level") == lid and w.get("kind", "line") == "line"}
        for o in doc.get("openings") or ():
            w = walls.get(o.get("wall"))
            glass = o.get("kind") == "window" or o.get("op") == "shop" \
                or o.get("leaf") in ("glass", "half", "pattern")
            if w is None or not glass:
                continue
            for k in ("in", "out"):
                at.append(IN._before(w, float(o["pos"]), IN._side_of(
                    {"room": k}, w), 0.05))
        for r in doc.get("structure") or ():
            if r.get("type") != "drapery":
                continue
            _o, w, pos = IN.stands(r, doc)
            if w is not None and w.get("level") == lid:
                at.append(IN._before(w, float(pos), IN._side_of(r, w), 0.05))
    except Exception:  # noqa: BLE001 — none found: none
        pass
    out = []
    inside = poly.buffer(0.02)
    for a, b in sides:
        seg = LineString([a, b])
        if any(inside.contains(Point(p)) and seg.distance(Point(p)) < 0.12
               for p in at):
            out.append([list(a), list(b)])
    return out


def element_faces(e: dict, doc: dict, info: dict) -> list:
    """Its faces in the model, as ``compat.mesh_of`` takes them: each with
    its colour and its NAMED material."""
    spec = spec_at(e, doc, info)
    if spec is None:
        return []
    try:
        got = faces(spec)
    except Exception:  # noqa: BLE001 — a shape shapely refuses: none
        return []
    return [dict({"loop": f["loop"], "holes": f["holes"],
                  "color": color(f["mat"]),
                  "attrs": {"mat": mat_name(f["mat"])}},
                 **({"curve": True} if f.get("curve") else {}))
            for f in got]


# ---- F2: editing it (its window, its grips) -------------------------------------
#: a level's values the window and the grips change — what a model
#: changed for another keeps of them (``carry``)
KEEP = ("inset", "width", "drop", "mat", "side", "corners", "r", "fit", "w",
        "l", "angle", "frame")
#: the parts of a level made of parts: what of them is kept
KEEP_IN = {"cove": ("side", "c", "t"), "boards": ("w", "joint", "angle"),
           "band": None}
#: the finishes a level's face and risers take (LED, spot, trim: pieces')
FACE_MATS = ("gypsum", "grey", "oak", "walnut", "black")
INLAY_MATS = ("gold", "silver", "black")
#: a ceiling has at least one level, at most this many
MAX_LEVELS = 12


def _spots_moved(spec: dict, where) -> None:
    """The spots follow their level: ``where(k)`` → its new index, or None
    (its level gone: those spots go)."""
    out = []
    for sp in spec.get("spots") or ():
        if sp.get("at"):
            out.append(sp)
            continue
        k = where(int(sp.get("level", 0)))
        if k is not None:
            out.append(dict(sp, level=k))
    if out:
        spec["spots"] = out
    else:
        spec.pop("spots", None)


def new_level(spec: dict, after: int | None = None) -> dict:
    """A level to add after ``after`` (the last one: None) — one step in
    from it, a little higher: a ring after a ring that stops; an island in
    the middle after one that reaches it."""
    lvs = spec.get("levels") or []
    lv = lvs[after if after is not None else -1] if lvs else None
    if lv is None:
        return _ring(0.0, 0.45, 0.15)
    drop = round(max(float(lv.get("drop", 0.1)) - 0.06, 0.02), 4)
    if lv.get("shape", "ring") == "ring" and lv.get("width") is not None:
        a = round(float(lv.get("inset", 0.0)) + float(lv["width"]), 4)
        return _ring(a, 0.40, drop, mat=lv.get("mat", "gypsum"),
                     side=lv.get("side", lv.get("mat", "gypsum")))
    return _island(drop, fit=round(max(float(lv.get("inset", 0.0)), 0.0)
                                   + 0.80, 4))


def add_level(spec: dict, after: int | None = None) -> tuple:
    """(the spec with a level more, its index) — painted over those before
    it: the spots of the levels after it move one on."""
    s = copy.deepcopy(spec)
    lvs = s.setdefault("levels", [])
    if len(lvs) >= MAX_LEVELS:
        return s, (after if after is not None else len(lvs) - 1)
    at = len(lvs) if after is None else min(after + 1, len(lvs))
    lvs.insert(at, new_level(spec, after))
    _spots_moved(s, lambda k: k + 1 if k >= at else k)
    return s, at


def copy_level(spec: dict, i: int) -> tuple:
    """(the spec with level ``i`` twice — the copy right after it, its
    index)."""
    s = copy.deepcopy(spec)
    lvs = s.get("levels") or []
    if not 0 <= i < len(lvs) or len(lvs) >= MAX_LEVELS:
        return s, i
    lvs.insert(i + 1, copy.deepcopy(lvs[i]))
    _spots_moved(s, lambda k: k + 1 if k > i else k)
    return s, i + 1


def remove_level(spec: dict, i: int) -> tuple:
    """(the spec without level ``i`` — its spots go with it —, the level to
    show now). The last one stays: a ceiling has one."""
    s = copy.deepcopy(spec)
    lvs = s.get("levels") or []
    if not 0 <= i < len(lvs) or len(lvs) < 2:
        return s, i
    lvs.pop(i)
    _spots_moved(s, lambda k: None if k == i else (k - 1 if k > i else k))
    return s, min(i, len(lvs) - 1)


def move_level(spec: dict, i: int, j: int) -> tuple:
    """(the spec with level ``i`` put at ``j`` — painted before / after the
    others —, ``j``)."""
    s = copy.deepcopy(spec)
    lvs = s.get("levels") or []
    if not (0 <= i < len(lvs) and 0 <= j < len(lvs)) or i == j:
        return s, i
    lv = lvs.pop(i)
    lvs.insert(j, lv)
    order = list(range(len(lvs) + 1))
    order.pop(i)
    order.insert(j, i)
    new = {old: k for k, old in enumerate(order)}
    _spots_moved(s, lambda k: new.get(k, k))
    return s, j


def carry(spec: dict, was: str, kind: str) -> dict:
    """Model ``kind`` for a ceiling made from ``was`` and then edited: the
    new model's shape, with what the user changed kept — level by level,
    the sizes and materials that differ from ``was``'s; levels added kept
    on top (PLANO_FORROS §4.3, as ``library.drape_fittings``)."""
    now = clean_spec(spec)
    base = preset(was) if was in BY_KEY else None
    new = preset(kind)
    if now is None or base is None:
        return new
    if now["mat"] != base["mat"]:
        new["mat"] = now["mat"]
    blv, nlv = base["levels"], new["levels"]
    for i, lv in enumerate(now["levels"]):
        if i >= len(blv):                       # one the user added
            if len(nlv) < MAX_LEVELS:
                nlv.append(copy.deepcopy(lv))
            continue
        if i >= len(nlv) or lv["shape"] != blv[i]["shape"] \
                or nlv[i]["shape"] != lv["shape"]:
            continue
        b, n = blv[i], nlv[i]
        for k in KEEP:
            if lv.get(k) != b.get(k) and (k in n or k in lv):
                if lv.get(k) is None:
                    n.pop(k, None) if k != "width" else n.update(width=None)
                else:
                    n[k] = copy.deepcopy(lv[k])
        for k, subs in KEEP_IN.items():
            if lv.get(k) == b.get(k):
                continue
            if lv.get(k) is None:               # taken off
                n.pop(k, None)
            elif subs is None or n.get(k) is None or b.get(k) is None:
                n[k] = copy.deepcopy(lv[k])     # put on / its own
            else:
                for q in subs:
                    if lv[k].get(q) != b[k].get(q):
                        n[k][q] = lv[k][q]
        for k in ("inlays", "crown"):
            if lv.get(k) != b.get(k):
                if lv.get(k):
                    n[k] = copy.deepcopy(lv[k])
                else:
                    n.pop(k, None)
    for k in ("roses", "pocket"):           # the pieces: as he left them
        if now.get(k) != base.get(k):
            if now.get(k):
                new[k] = copy.deepcopy(now[k])
            else:
                new.pop(k, None)
    sp_now, sp_base = now.get("spots") or [], base.get("spots") or []
    if sp_now != sp_base:
        if not sp_now:
            new.pop("spots", None)
        elif sp_base and new.get("spots"):
            d = sp_now[0].get("d")              # their size, on the new ones
            if d != sp_base[0].get("d"):
                for sp in new["spots"]:
                    sp["d"] = d
        else:
            new["spots"] = [sp for sp in copy.deepcopy(sp_now)
                            if sp.get("at") or
                            sp.get("level", 0) < len(new["levels"])]
    return clean_spec(new)


def level_text(lv: dict) -> str:
    """A level's line in the window's list (English: the window translates
    its words — ``i18n.tr_parts``)."""
    cm = round(float(lv.get("drop", 0.0)) * 100)
    if lv.get("shape", "ring") == "ring":
        if float(lv.get("inset", 0.0)) <= 1e-6 and lv.get("width") is None:
            what = "Whole room"
        elif lv.get("width") is None:
            what = "Middle"
        else:
            what = "Border"
    elif lv.get("grid"):
        what = "Coffers"
    else:
        what = {"rect": "Rectangle", "diamond": "Diamond",
                "circle": "Circle", "oval": "Oval",
                "drawn": "Drawn shape"}.get(
                    lv.get("figure", "rect"), "Rectangle")
    return f"{what} · {cm} cm"


# its grips — pure: ui.py makes them ``grips.Grip``; the values set back by
# ``grip_set``
def _anchor(room) -> tuple:
    """The room's longest side: (its middle, the way along it, the way in)."""
    ring = list(room.exterior.coords)
    best = max(zip(ring, ring[1:]),
               key=lambda e: math.hypot(e[1][0] - e[0][0], e[1][1] - e[0][1]))
    (ax, ay), (bx, by) = best
    L = math.hypot(bx - ax, by - ay) or 1.0
    u = ((bx - ax) / L, (by - ay) / L)
    m = ((ax + bx) / 2, (ay + by) / 2)
    n = (-u[1], u[0])
    if not room.buffer(1e-6).contains(Point(m[0] + n[0] * 0.01,
                                            m[1] + n[1] * 0.01)):
        n = (-n[0], -n[1])
    return m, u, n


def _drawn_box(lv: dict) -> tuple:
    """A drawn figure's middle (x, y — its box's, in the room's frame) and
    half its width along x, at its size 1."""
    r = (lv.get("rings") or [[]])[0]
    if not r:
        return 0.0, 0.0, 0.5
    xs = [float(p[0]) for p in r]
    ys = [float(p[1]) for p in r]
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
            max((max(xs) - min(xs)) / 2, 1e-3))


def _drawn_half(lv: dict) -> float:
    """Half a drawn figure's width along the room (at its size 1)."""
    return _drawn_box(lv)[2]


def grip_list(spec: dict) -> list:
    """[{key, p (x, y, z), axis, base, tip, extra}…] — per level: a ring's
    inset (and where a border stops), an island's size; each level's drop.
    Laid along the room's longest side (rings) and across its middle
    (islands), each where it is seen."""
    pieces, room, info = field(spec)
    fr = frame_of(room)
    top = float(spec["top"])
    (mx, my), u, n = _anchor(room)
    lvs = spec.get("levels", ())
    starts = {round(float(lv.get("inset", 0.0)), 4) for lv in lvs
              if lv.get("shape", "ring") == "ring"}
    out = []
    Z = (0.0, 0.0, -1.0)
    rings = 0
    for i, lv in enumerate(lvs):
        if info[i]["region"].is_empty:
            continue
        z = info[i]["z"]
        drop = float(lv.get("drop", 0.0))
        if lv.get("shape", "ring") == "ring":
            a = float(lv.get("inset", 0.0))
            # (rings one after another: each its own place along the side)
            s = 0.60 * rings
            rings += 1
            px, py = mx + u[0] * s, my + u[1] * s
            out.append({"key": f"in{i}",
                        "p": (px + n[0] * a, py + n[1] * a, z),
                        "axis": (n[0], n[1], 0.0), "base": a,
                        "tip": "How far in from the walls", "extra": {}})
            w = lv.get("width")
            if w is not None and round(a + float(w), 4) not in starts:
                b = a + float(w)
                out.append({"key": f"wd{i}",
                            "p": (px + n[0] * b, py + n[1] * b, z),
                            "axis": (n[0], n[1], 0.0), "base": float(w),
                            "tip": "How wide it is", "extra": {}})
            q = a + (float(w) / 2 if w is not None else 0.30)
            out.append({"key": f"dr{i}",
                        "p": (px + n[0] * q + u[0] * 0.25,
                              py + n[1] * q + u[1] * 0.25, z),
                        "axis": Z, "base": drop,
                        "tip": "How far down from the ceiling",
                        "extra": {"top": top}})
            continue
        if lv.get("grid"):
            c = info[i]["region"].centroid
            out.append({"key": f"dr{i}", "p": (c.x, c.y, z), "axis": Z,
                        "base": drop, "tip": "How far down from the ceiling",
                        "extra": {"top": top}})
            continue
        at = lv.get("at", (0.0, 0.0))
        if lv.get("figure") == "drawn":     # (its grip at its own middle)
            c = _drawn_box(lv)
            t = math.radians(float(lv.get("angle", 0.0)))
            at = (at[0] + c[0] * math.cos(t) - c[1] * math.sin(t),
                  at[1] + c[0] * math.sin(t) + c[1] * math.cos(t))
        ang = math.radians(fr[2] + float(lv.get("angle", 0.0)))
        ux, uy = math.cos(ang), math.sin(ang)
        a0 = math.radians(fr[2])
        cx = fr[0] + at[0] * math.cos(a0) - at[1] * math.sin(a0)
        cy = fr[1] + at[0] * math.sin(a0) + at[1] * math.cos(a0)
        if lv.get("figure") == "drawn":
            half = float(lv.get("sc", 1.0)) * _drawn_half(lv)
            key, axis, base = f"sz{i}", (ux, uy, 0.0), half
            tip = "Its size"
        elif lv.get("fit") is not None:
            f = float(lv["fit"])
            half = (fr[3] - 2 * f) / 2
            if lv.get("figure") == "circle":
                half = min(fr[3] - 2 * f, fr[4] - 2 * f) / 2
            key, axis, base = f"fit{i}", (-ux, -uy, 0.0), f
            tip = "Its size — how far in from the walls"
        else:
            w, ln = float(lv.get("w", 1.0)), float(lv.get("l",
                                                          lv.get("w", 1.0)))
            half = (min(w, ln) if lv.get("figure") == "circle" else w) / 2
            key, axis, base = f"sz{i}", (ux, uy, 0.0), half
            tip = "Its size"
        if half <= 0.02:
            continue
        out.append({"key": key, "p": (cx + ux * half, cy + uy * half, z),
                    "axis": axis, "base": base, "tip": tip, "extra": {}})
        out.append({"key": f"dr{i}",
                    "p": (cx + ux * half * 0.5, cy + uy * half * 0.5, z),
                    "axis": Z, "base": drop,
                    "tip": "How far down from the ceiling",
                    "extra": {"top": top}})
    return out


def grip_set(spec: dict, key: str, v: float) -> tuple:
    """(the spec with grip ``key`` at ``v``, why not or None)."""
    import re
    m = re.fullmatch(r"(in|wd|dr|fit|sz)(\d+)", key or "")
    s = clean_spec(spec)
    if m is None or s is None or int(m.group(2)) >= len(s["levels"]):
        return spec, "Gone"
    what, i = m.group(1), int(m.group(2))
    lv = s["levels"][i]
    v = float(v)
    if what == "in":
        if v < 0.0:
            return spec, "It starts at the walls"
        lv["inset"] = round(v, 4)
    elif what == "wd":
        if v < 0.02:
            return spec, "A border at least 2 cm wide"
        lv["width"] = round(v, 4)
    elif what == "dr":
        if not 0.0 <= v <= 1.5:
            return spec, "From the ceiling down to 1.5 m"
        lv["drop"] = round(v, 4)
    elif what == "fit":
        lv["fit"] = round(v, 4)
    elif lv.get("figure") == "drawn":       # sz: its size, its shape kept
        if v < 0.05:
            return spec, "Too small"
        lv["sc"] = round(v / max(_drawn_half(lv), 1e-6), 4)
    else:                                   # sz: half its width
        if v < 0.05:
            return spec, "Too small"
        w = float(lv.get("w", 1.0))
        k = 2 * v / max(w, 1e-6)
        lv["w"] = round(2 * v, 4)
        if lv.get("l") is not None:         # (its shape kept)
            lv["l"] = round(float(lv["l"]) * k, 4)
    got = clean_spec(s)
    return (got, None) if got is not None else (spec, "Gone")


# ---- F4: a shape you drew (PLANO_FORROS §4.4) --------------------------------------
#: a drawn face smaller than this is no ceiling's figure
SHAPE_MIN = 0.01        # m²
WHY_SHAPE_SMALL = "Too small for a ceiling's figure"
WHY_SHAPE_LEVEL = ("Not lying level — a ceiling's shape is a face drawn "
                   "flat, as in the plan")
#: m: a level's outline put back in the drawing, over the level's floor
OUTLINE_UP = 0.05


def _local(fr, x: float, y: float) -> tuple:
    """A plan point in the room's frame (its middle, its long side x)."""
    a = math.radians(fr[2])
    dx, dy = x - fr[0], y - fr[1]
    return (dx * math.cos(a) + dy * math.sin(a),
            -dx * math.sin(a) + dy * math.cos(a))


def drawn_level(spec: dict, i: int, rings) -> tuple:
    """(the spec with level ``i`` the figure drawn — ``rings`` of (x, y[,
    z]) in the plan, the outline first —, why not or None). It stays where
    it was drawn (in the room's frame: the room moved, it goes with it);
    its height, finishes, edge and boards kept. ``spec``: ``spec_at``'s."""
    s = clean_spec(spec)
    if s is None or not 0 <= i < len(s["levels"]):
        return spec, "Gone"
    try:
        poly = Polygon([p[:2] for p in rings[0]],
                       [[p[:2] for p in h] for h in rings[1:]]).buffer(0)
    except Exception:  # noqa: BLE001
        return spec, WHY_SHAPE_SMALL
    if poly.is_empty or poly.area < SHAPE_MIN:
        return spec, WHY_SHAPE_SMALL
    fr = frame_of(_room(spec))
    big = max(_polys(poly), key=lambda q: q.area)
    loc = [[list(_local(fr, x, y)) for x, y in list(r.coords)[:-1]]
           for r in [big.exterior, *big.interiors]]
    lv = s["levels"][i]
    new = {"shape": "island", "figure": "drawn", "rings": loc,
           "drop": lv["drop"], "mat": lv["mat"], "side": lv["side"]}
    for k in ("cove", "band", "inlays", "boards", "crown", "frame"):
        if k in lv:
            new[k] = copy.deepcopy(lv[k])
    if lv.get("corners") in ("round", "chamfer", "steps"):
        new["corners"], new["r"] = lv["corners"], lv.get("r", 0.0)
        if "ns" in lv:
            new["ns"] = lv["ns"]
    s["levels"][i] = new
    got = clean_spec(s)
    return (got, None) if got is not None else (spec, WHY_SHAPE_SMALL)


def level_outline(spec: dict, i: int) -> list:
    """Level ``i``'s outline as seen in the plan — [rings [(x, y)…], the
    outline first]… one per piece — to put back in the drawing («Edit
    outline»). ``spec``: ``spec_at``'s."""
    _pieces, _room, info = field(spec)
    if not 0 <= i < len(info):
        return []
    # (its own shape — what levels after it cover too)
    whole = _snap(info[i]["region"].buffer(0))
    return [[[(x, y) for x, y in list(r.coords)[:-1]]
             for r in [q.exterior, *q.interiors]] for q in _polys(whole)]


# ---- F5: the ceiling plan and the quantities (PLANO_FORROS §7) ------------------
#: a part of a level smaller than this gets no height on the plan (m²)
MARK_MIN = 0.05


def _z_groups(pieces, info, top) -> dict:
    """{its height: what is seen at it} — each level at its own height
    (its grooves and joints with it), the ceiling plane at the top."""
    out: dict = {}
    for p, z, _m, _s, w in pieces:
        if w >= 0:
            z = info[w]["z"]
        elif w == -1 or w == POCKET:
            z = top
        elif w != ROSE:
            continue
        out.setdefault(round(z, 4), []).append(p)
    return {z: _union(ps) for z, ps in out.items()}


def plan_marks(spec: dict) -> dict:
    """What a reflected ceiling plan draws of it (seen from above, as
    the norm's mirror): {"lines": [((x, y), (x, y))…] — every edge between
    its faces (a level's outline, its boards, strips, a rosette, the
    pocket), not the walls' —, "heights": [(x, y, z, part)…] — one per
    part of each height, at its most inner point (a narrow one too: the
    sheet takes its text out with a leader) —, "spots": [(x, y, d)…]}.
    ``spec``: ``spec_at``'s."""
    pieces, room, info = field(spec)
    top = float(spec["top"])
    walls = room.boundary.buffer(0.004)
    seen = [p for p, _z, _m, _s, w in pieces if w >= -1 or w in (ROSE,
                                                                  POCKET)]
    edges = unary_union([q.boundary for p in seen for q in _polys(_snap(p))])
    edges = edges.difference(walls)
    lines = []
    for g in getattr(edges, "geoms", [edges]):
        if g.is_empty or not hasattr(g, "coords"):
            continue
        c = list(g.coords)
        lines += [(tuple(a[:2]), tuple(b[:2])) for a, b in zip(c, c[1:])
                  if math.dist(a[:2], b[:2]) > 1e-4]
    heights = []
    from shapely.ops import polylabel
    for z, g in sorted(_z_groups(pieces, info, top).items()):
        for q in _polys(g):
            if q.area < MARK_MIN:
                continue
            try:
                c = polylabel(q, 0.02)
            except Exception:  # noqa: BLE001
                c = q.representative_point()
            heights.append((c.x, c.y, z, q))
    spots = []
    for p, _z, m, _s, w in pieces:
        if w == -2 and m == "spot":
            c = p.centroid
            spots.append((c.x, c.y, round(2 * math.sqrt(p.area / math.pi),
                                          3)))
    return {"lines": lines, "heights": heights, "spots": spots}


def quantities(spec: dict) -> dict:
    """What it takes (PLANO_FORROS §7): {"area" — m² of ceiling, every
    face seen from below —, "levels": [(its name, m²)…], "risers" — m of
    the steps' faces —, "crowns": {profile: m}, "inlays", "led" — m —,
    "spots", "roses" — how many —, "pocket" — m}. ``spec``: ``spec_at``'s."""
    pieces, room, info = field(spec)
    top = float(spec["top"])
    groups = _z_groups(pieces, info, top)
    area = room.area                    # (wall to wall, its spots too)
    lv_area = []
    for i, lv in enumerate(spec.get("levels", ())):
        a = _union([p for p, *_r, w in pieces if w == i]).area
        lv_area.append((i, round(a, 3)))
    walls = room.boundary.buffer(0.004)
    lamps = [p.buffer(0.02) for p, _z, _m, _s, w in pieces if w == -2]
    edges = unary_union([g.boundary for g in groups.values()]) \
        .difference(walls)
    if lamps:                           # (a spot's hole is no step)
        edges = edges.difference(_union(lamps))
    risers = edges.length
    inlays = 0.0
    for p, z, _m, _s, w in pieces:
        if w >= 0 and abs(z - (info[w]["z"] + GROOVE)) < 1e-6:
            inlays += p.length / 2
    crowns: dict = {}
    led = 0.0
    for f in faces(spec):
        if f.get("crown"):
            k, m = f["crown"]
            crowns[k] = crowns.get(k, 0.0) + m
        if f.get("mat") == "led":       # (a thin strip: half its rim)
            for lp in [f["loop"]] + list(f.get("holes") or ()):
                led += sum(math.dist(a[:2], b[:2]) for a, b in
                           zip(lp, lp[1:] + lp[:1])) / 2
    pk = spec.get("pocket") or {}
    pocket = sum(LineString(ln).length for ln in pk.get("lines") or ()
                 if len(ln) >= 2)
    roses = sum(1 for p, *_r, w in pieces if w == ROSE) and \
        len(spec.get("roses") or ())
    return {"area": round(area, 3), "levels": lv_area,
            "risers": round(risers, 3),
            "crowns": {k: round(v, 3) for k, v in crowns.items()},
            "inlays": round(inlays, 3), "led": round(led, 3),
            "spots": sum(1 for _p, _z, m, _s, w in pieces
                         if w == -2 and m == "spot"),
            "roses": int(roses), "pocket": round(pocket, 3)}


# ---- what the tool shows before the click; the cards ---------------------------
def outlines(spec: dict) -> list:
    """[(pts (x, y, z), closed)…]: the room at the ceiling and each level's
    outline at its height — what a click there makes, shown under the mouse
    (``RoomPickTool``'s lines)."""
    pieces, room, info = field(spec)
    out = []

    def rings(g, z):
        for p in _polys(g):
            for r in [p.exterior, *p.interiors]:
                out.append(([(x, y, z) for x, y in list(r.coords)[:-1]],
                            True))
    rings(room, float(spec["top"]))
    for k, lv in enumerate(info):
        seen = _union([p for p, *_r, w in pieces if w == k])
        rings(seen, lv["z"])
    return out


#: the card's room (m): the long side along x, as the tests' — every preset
#: fits it
CARD_ROOM = [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]


#: a card's heights made this many times taller: 10–30 cm steps in a 5 m
#: room read as a flat sheet at 96 px
CARD_RISE = 4.0


def card(kind: str) -> tuple:
    """A preset seen for its library card: (faces [(pts, holes, mat)…],
    lines [(a, b)…]) — turned upside down (the ceiling seen from below,
    drawn as a relief from above: what hangs lowest stands highest), each
    face looking where it shows; the steps' outlines as lines."""
    spec = dict(preset(kind), outline=CARD_ROOM, top=0.0)
    if spec.get("pocket"):              # (its slot along the far side)
        spec["pocket"] = dict(spec["pocket"], lines=[[CARD_ROOM[2],
                                                      CARD_ROOM[3]]])

    def up(pts):
        return [(x, y, -z * CARD_RISE) for x, y, z in reversed(pts)]
    faces_ = []
    for f in faces(spec):
        if f.get("up"):
            continue                    # (a lip's top: hidden from below)
        faces_.append((up(f["loop"]), [up(h) for h in f["holes"]],
                       f["mat"]))
    lines = []
    for pts, closed in outlines(spec):
        ps = [(x, y, -z * CARD_RISE) for x, y, z in pts]
        lines += list(zip(ps, ps[1:] + ps[:1] if closed else ps[1:]))
    return faces_, lines
