# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""ArchXQ structure — the ENGINE. Pure: no IngeTrazo, no Qt.

Columns, beams, slabs and footings, and how they sit with the walls,
level by level. ``build(doc, union)`` gives every element of the
building (walls too) with its faces, at its true heights:

- a level's SLAB has its top at the level's floor (+ its offset); the
  walls and columns of the level BELOW stop at its underside; a BEAM's
  height includes the slab: its top is flush with the slab's top, the rest
  hangs under it (how a 20×60 beam is specified);
- COLUMNS and BEAMS are 1 mm smaller on every face: inside a wall of the
  same width they hide (no two faces in one plane, nothing flickers);
  wider, they read as pilasters / downstand beams;
- a FOOTING hangs under its level's slab (its top at the slab's
  underside, or at the floor without a slab).

Records (``doc["structure"]``): {"id", "name", "type", "level", …}
    column  x, y, shape "rect"|"round", w, d (rect; round: w = Ø),
            angle (°), anchor "centre"|"corner", height "level"|m
    beam    a, b, w (width), h (height)
    slab    corners [[x, y]…], t, offset
    footing kind "pad": x, y, w, d (depth), angle
            kind "strip": a, b (or an arc's "m"), w, d
    roof    kind "gable"|"hip"|"flat"|"shed"|"hidden", corners, slope,
            overhang, go, t, fall, slopes, pauto, gutter,
            ridge "long"|"short", parapet, pt — on its level's wall tops
"""
from __future__ import annotations

import math

from . import corner_caps as CC
from . import beamshape as BS
from . import curved as CV
from . import layerview as LV
from . import walls as W

SHRINK = 0.001         # m off every face of columns and beams
#: …and of the ones FITTED inside a wall: the host draws edges with a
#: small depth offset, and 1 mm behind a wall's face their lines showed
#: through it (seen on the demo, 2026-10-03) — 1 cm hides them, and a
#: hidden structure 2 cm slimmer is never seen
FIT_SHRINK = 0.01
#: a beam's / a tall column's top under a FLOOR: 1 cm (at 1 mm their edges
#: showed through the slab's top surface — his screen, 2026-10-09)
TOP_GAP = 0.01
ROUND_SEGS = 24         # a round column's sides
TYPES = ("column", "beam", "slab", "footing", "roof", "ramp", "stair",
         "guard", "glazing", "street", "profile", "copy", "shaped", "panel",
         "drapery", "fceiling")
LABEL = {"column": "Column", "beam": "Beam", "slab": "Slab",
         "footing": "Footing", "wall": "Wall", "roof": "Roof",
         "ramp": "Ramp", "stair": "Stair", "guard": "Low wall",
         "glazing": "Grid", "street": "Street", "profile": "Profile",
         "copy": "Copies", "shaped": "Adopted", "panel": "Pattern panel",
         "drapery": "Curtain", "fceiling": "Feature ceiling"}


# ---- levels ------------------------------------------------------------------------
def slab_top(s: dict) -> float:
    """A slab's top over its level's floor — a CEILING's from its height,
    a BLOCK's from its base (0.15.0): a record just drawn has not been
    through ``model.load`` yet, its «offset» is still the tool's."""
    if s.get("ceiling"):
        return float(s.get("ch", 2.60)) + float(s["t"])
    if s.get("block"):
        return float(s.get("base", 0.0)) + float(s["t"])
    return float(s.get("offset", 0.0))


def slab_layers(s: dict) -> list:
    """A slab's layers, TOP → BOTTOM — a plain one (a ceiling, a block):
    its one core."""
    got = s.get("layers")
    if isinstance(got, list) and len(got) > 1 and not s.get("ceiling") \
            and not s.get("block"):
        return got
    return [{"id": "core", "name": "", "t": float(s["t"]), "role": "core"}]


def slab_core_t(s: dict) -> float:
    """How thick its CORE is (the concrete — a plain slab: all of it), its
    layers scaled to its thickness as they are built."""
    ls = slab_layers(s)
    t = float(s["t"])
    k = t / (sum(float(L["t"]) for L in ls) or t)
    return sum(float(L["t"]) * k for L in ls if L["role"] == "core")


def slab_above(s: dict) -> float:
    """How thick the finishes ON its core are (the floor, the screed…):
    its top is the finished floor, its core that much lower."""
    tot = 0.0
    for L in slab_layers(s):
        if L["role"] == "core":
            break
        tot += float(L["t"])
    return tot


def levels_info(doc: dict, elevations) -> dict:
    """Per level id: z0 (floor), height, the slab thickness ON it, and
    ``under`` = where things of this level stop (the next level's slab
    underside; the level's top without one)."""
    levels = doc["levels"]
    ground = doc["project"]["ground_level"] if doc.get("project") else 0.0
    elev = elevations(levels, ground)
    slab_t = {}
    for s in doc.get("structure") or []:
        # (a block or a ceiling is no floor: it never sets the level's slab)
        if s["type"] == "slab" and not s.get("block") \
                and not s.get("ceiling"):
            slab_t[s["level"]] = max(slab_t.get(s["level"], 0.0),
                                     float(s["t"]) - float(s.get("offset", 0)))
    out = {}
    for i, lv in enumerate(levels):
        top = elev[i] + float(lv["height"])
        above = levels[i + 1]["id"] if i + 1 < len(levels) else None
        out[lv["id"]] = {"z0": elev[i], "height": float(lv["height"]),
                         "slab": slab_t.get(lv["id"], 0.0),
                         "under": top - (slab_t.get(above, 0.0) if above
                                         else 0.0)}
    return out


PIT_EDGE = 0.002        # m — this near an excavation's side = on it


def _on_side(p, poly) -> bool:
    """``p`` lies ON a side of ``poly`` (a hair off counts)."""
    n = len(poly)
    for i in range(n):
        (ax, ay), (bx, by) = poly[i][:2], poly[(i + 1) % n][:2]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 < 1e-12:
            continue
        t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
        if math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy) <= PIT_EDGE:
            return True
    return False


def footing_ground(doc: dict, info: dict, lid: str, f: dict) -> float | None:
    """``ground_under`` a FOOTING. One whose line is an excavation's very
    side is in the excavation, whichever side it is (support #120,
    25/11/2026: a strip drawn round a pit had two of its sides in it and
    the other two 1.5 m up, out of the ground). A strip all along in a pit
    whose floor slopes: the lowest of it — level, never out of the floor."""
    if f.get("kind") != "strip":
        return ground_below(doc, info, lid, (float(f["x"]), float(f["y"])),
                            edge=True)
    a, b = f["a"], f["b"]
    mid = ground_below(doc, info, lid,
                       ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), edge=True)
    if mid is None or f.get("m"):
        return mid
    gs = [ground_below(doc, info, lid, (a[0] + (b[0] - a[0]) * k / 8,
                                        a[1] + (b[1] - a[1]) * k / 8),
                       edge=True) for k in range(9)]
    return mid if any(g is None for g in gs) else min(gs)


def ground_under(doc: dict, info: dict, lid: str, p,
                 edge: bool = False) -> float | None:
    """The excavation's floor under a point of level ``lid``, when it lies
    BELOW that level's floor and no other floor comes between — the
    lowest basement sitting in a pit 30 cm deeper than its floor. Its
    columns and footings reach down to that ground instead of hanging in
    the air (his ask, 2026-10-06: «Base −0.30, Height 6.30» by hand was
    confusing). None = nothing to reach for. ``edge``: a point ON a pit's
    side is in it (a footing's)."""
    from . import plotgeo
    from . import terrain as T
    z0 = info[lid]["z0"]
    low = None
    for d in doc.get("digs") or []:
        if T.is_fill(d) or not (plotgeo.inside_polygon(p, d["corners"])
                                or edge and _on_side(p, d["corners"])):
            continue
        z = T.bottom_at(d, doc, p)
        low = z if low is None else min(low, z)
    if low is None or low >= z0 - 1e-4:
        return None
    if any(low - 1e-4 <= v["z0"] < z0 - 1e-4 for k, v in info.items()
           if k != lid):
        return None                    # a floor in between holds it
    return low


# ---- a RAISED FLOOR (#32, Sept — PLANO_PISO_ELEVADO.md, his OK 01/12/2026) ---------
#: m the foundation goes into the ground by default (as a low wall «on: auto»
#: does — guards.GROUND_SINK): never a face in the ground's plane
FD_SINK = 0.10
FD_SINK_MAX = 1.5
#: m — the ground this far under a floor's underside, or more, is «below»
FD_MIN = 0.001
_GROUND_MEMO: dict = {}
#: the colour a FOUNDATION WALL is built with (raised.py) — its material
#: part «Foundation» (materials.paint); concrete grey for the eye
FOUNDATION_COLOR = (0.63, 0.63, 0.61, 1.0)
#: the walls built with a foundation under them, at the last build (their
#: Material tab shows the part) — read afresh at each build, as W.SUNK
FOUNDED: set = set()


def foundations_of(doc: dict, elevations) -> dict:
    """{wall id: (level id, bottom, top, its plan pieces)} — every raised
    floor's foundation wall (#32) as ``build`` makes it: the quantities,
    the IFC tags. {}: none (the Lite, «Foundation: Off», on the ground)."""
    if not raised_on(doc):
        return {}
    info = levels_info(doc, elevations)
    struct = doc.get("structure") or []
    walls = doc.get("walls") or []
    cuts, out = None, {}
    for lid, li in info.items():
        mine = [w for w in walls if w["level"] == lid]
        if not mine:
            continue
        plans, _found = W.corners(mine)
        lv_slabs = [e for e in struct if e["level"] == lid
                    and e["type"] == "slab" and why_not(e) is None
                    and not e.get("block") and not e.get("ceiling")]
        if cuts is None:
            cuts = flight_cuts(doc, elevations)
        drops = wall_drops(_drop_walls(mine), plans, lv_slabs, li["slab"],
                           _depth_under(doc, info, lid),
                           slab_openings(struct, lid, cuts),
                           _has_below(info, lid))
        for wid, (bot, top) in _foundations(doc, info, lid, mine, plans,
                                            drops, struct).items():
            out[wid] = (lid, bot, top, plans.get(wid) or ())
    return out


_FD_SEEN = [None]
#: the parts of the document ``founded_now`` read last — themselves, not a
#: copy: the same objects are the same document, FOUNDED holds for it. (In
#: a build every wall face asks — materials.wall_face_mat, the joints —
#: and each read the whole document again: +30 % on his corporate
#: building, with no foundation in it; verificação 0.31.0, V9, 01/12/2026)
_FD_PARTS = [None]


def _fd_parts(doc: dict) -> tuple:
    return tuple(doc.get(k) for k in ("walls", "project", "plot", "digs",
                                      "pavings", "levels", "structure"))


def _fd_key(doc: dict) -> int:
    return hash(repr((doc.get("walls"), doc.get("project"), doc.get("plot"),
                      doc.get("digs"), doc.get("pavings"), doc.get("levels"),
                      [e for e in doc.get("structure") or ()
                       if e.get("type") in ("footing", "slab")])))


def founded_now(doc: dict, ids) -> bool:
    """Any of the walls ``ids`` on a foundation wall: ``FOUNDED`` (the last
    build), read again from the document when it is not there and the
    walls, the ground or the levels changed since — a Ctrl+Z puts them back
    without a build (the «Foundation» part, the material part)."""
    ids = {i for i in ids or () if i}
    if not ids or not raised_on(doc):
        return False
    # (the document first, FOUNDED after: a Ctrl+Y that took a wall's
    # foundation away left it in FOUNDED — its Material tab still offered
    # «Foundation»; verificação 0.31.0, V4, 01/12/2026)
    parts = _fd_parts(doc)
    last = _FD_PARTS[0]
    if last is not None and all(a is b for a, b in zip(last, parts)):
        return bool(ids & FOUNDED)    # the very document read last
    _FD_PARTS[0] = parts
    key = _fd_key(doc)
    if key == _FD_SEEN[0]:
        return bool(ids & FOUNDED)
    _FD_SEEN[0] = key
    from . import model as M
    try:
        fd = foundations_of(doc, M.elevations)
    except Exception:  # noqa: BLE001 — none then, never in the way
        return False
    FOUNDED.difference_update(w["id"] for w in doc.get("walls") or ())
    FOUNDED.update(fd)
    return bool(ids & FOUNDED)

def _foundations(doc, info, lid, mine, plans, drops, struct) -> dict:
    """``raised.foundations`` (the Pro's — a Lite has no raised.py: none)."""
    if not mine or not raised_on(doc):
        return {}
    try:
        from . import raised as RZ
    except ImportError:
        return {}
    foots = [e for e in struct if e["level"] == lid
             and e["type"] == "footing" and why_not(e) is None]
    try:
        return RZ.foundations(doc, info, lid, mine, plans, drops, foots)
    except Exception:  # noqa: BLE001 — the walls as before, never broken
        import traceback
        traceback.print_exc()
        return {}


def with_foundation(faces: list, pieces, fd, wall_foot: float) -> list:
    """A wall's faces with its foundation under it (``fd`` = (bottom,
    top)): where it meets the wall's foot, one solid (neither face in
    that plane kept)."""
    from . import raised as RZ
    bot, top = fd
    merged = abs(top - wall_foot) < 1e-6
    if merged:
        faces, gone = RZ.drop_foot(faces, top)
        merged = gone > 0
    return list(faces) + RZ.faces(pieces, bot, top, merged)


def raised_on(doc: dict) -> bool:
    """The foundation goes down to the ground by itself (the Pro's; the
    project's «Foundation under the outside walls»: Auto, by default)."""
    from . import edition
    if edition.lite():
        return False
    return ((doc.get("project") or {}).get("foundation", "auto")
            or "auto") != "off"


def fd_sink(doc: dict) -> float:
    """How far into the ground the foundation goes (the project's «Into the
    ground»)."""
    try:
        v = float((doc.get("project") or {}).get("fd_sink", FD_SINK))
    except (TypeError, ValueError):
        v = FD_SINK
    return min(max(v, 0.0), FD_SINK_MAX)


def ground_reader(doc: dict):
    """(x, y) → the ground as made (terrain.ground_fn, pavings' tops too);
    no plot: the datum, 0.00. Kept for the same plot / excavations /
    pavings (read many times in one build)."""
    from . import terrain as T
    key = repr((doc.get("plot"), doc.get("digs"), doc.get("pavings")))
    got = _GROUND_MEMO.get(key)
    if got is None:
        fn = T.ground_fn(doc, pavings=True)
        got = fn if fn is not None else (lambda x, y: 0.0)
        _GROUND_MEMO.clear()                 # (one document at a time)
        _GROUND_MEMO[key] = got
    return got


def ground_below(doc: dict, info: dict, lid: str, p,
                 edge: bool = False) -> float | None:
    """Where a footing's top / a column's foot of level ``lid`` goes down
    to: an excavation's floor (``ground_under``, as ever) — or, on a RAISED
    FLOOR (#32), the ground under it, ``fd_sink`` deep, when it lies under
    the level's floor's underside and no other floor comes between (the
    lowest floor over the ground). None: nothing to reach for — a floor
    on the ground stays exactly as it was."""
    g = ground_under(doc, info, lid, p, edge)
    if g is not None or not raised_on(doc):
        return g
    li = info.get(lid)
    if li is None:
        return None
    under = li["z0"] - li["slab"]
    z = ground_reader(doc)(float(p[0]), float(p[1]))
    if z > under - FD_MIN:
        return None                    # the floor stands in the ground
    if any(z - 1e-4 <= v["z0"] < li["z0"] - 1e-4 for k, v in info.items()
           if k != lid):
        return None                    # a floor in between holds it
    return z - fd_sink(doc)


def deepest_below(doc: dict, elevations) -> float | None:
    """The lowest point the structure reaches into the ground — its
    footings' bottoms, its columns' feet — as ``build`` makes them; None
    = no footing nor column. The terrain's ground goes down under it (a
    customer's report, 2026-10-13: footings poked out under the ground's
    bottom, and showed in the sections)."""
    info = levels_info(doc, elevations)
    low = None
    for e in doc.get("structure") or []:
        lid = e.get("level")
        if lid not in info or why_not(e):
            continue
        li = info[lid]
        z = None
        if e["type"] == "footing":
            top = li["z0"] - li["slab"]
            g = footing_ground(doc, info, lid, e)
            top = top if g is None else min(top, g)
            if e.get("zt") is not None:     # under a row's grade beam
                top = li["z0"] + float(e["zt"])
            z = top - float(e["d"])
        elif e["type"] == "column":
            z = li["z0"] + float(e.get("base", 0.0))
            if float(e.get("base", 0.0)) <= 0:
                g = ground_below(doc, info, lid, column_centre(e))
                z = z if g is None else min(z, g)
        elif e["type"] == "beam" and beam_own(e):
            # (a grade beam under the floor: the ground goes under it too)
            z = li["z0"] + float(e.get("zt", 2.5)) - float(e["h"])
        if z is not None:
            low = z if low is None else min(low, z)
    return low


# ---- plans ---------------------------------------------------------------------------
def _rot(p, c, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * ca - y * sa, c[1] + x * sa + y * ca)


# ---- a shaped outline: «poly» (PLANO_CONTORNO_JUNTAS C1, 12/11/2026) ----------------
#: a column's / a pad's own outline: its corners ``pts`` in the piece's own
#: frame — off its insertion point (x, y), before its ``angle``. Moved: only
#: x, y; turned: only the angle; its corners go with it. ``w``, ``d`` = the
#: box round it (labels, the bar, whoever reads them).
POLY_MIN_AREA = 0.05 * 0.05       # m² — smaller is refused (as a slab)


def is_poly(e: dict) -> bool:
    return e.get("shape") == "poly" and len(e.get("pts") or ()) >= 3


#: its curves (the shape editor, 17/11/2026): ``curves`` = {"r": {i: radius},
#: "arc": {i: sagitta}} on its control corners ``pts`` (curved.py's format;
#: the corners then always anti-clockwise) — ``poly_world`` expands them
#: (each curve within 1 mm), so whoever reads the outline gets it as built;
#: the grips and edits work on the control corners (``outline_ctrl``).
def poly_curves(e: dict) -> dict | None:
    """A «poly» piece's curves, clean — None when it has none."""
    if not is_poly(e) or not e.get("curves"):
        return None
    c = CV.clean(e.get("curves"))
    return c if (c["r"] or c["arc"]) else None


def _to_plan(e: dict, loc) -> list:
    x, y = float(e["x"]), float(e["y"])
    a = math.radians(float(e.get("angle", 0.0)))
    ca, sa = math.cos(a), math.sin(a)
    return [(x + float(p[0]) * ca - float(p[1]) * sa,
             y + float(p[0]) * sa + float(p[1]) * ca) for p in loc]


def poly_local(e: dict) -> list:
    """A «poly» piece's outline in its own frame, its curves expanded."""
    cv = poly_curves(e)
    if cv:
        return [tuple(p) for p in CV.expand(e["pts"], cv)]
    return [(float(p[0]), float(p[1])) for p in e["pts"]]


def poly_box(e: dict) -> tuple:
    """(x0, y0, x1, y1): the box round a «poly» piece in its own frame, as
    built — its arcs' farthest points exact."""
    cv = poly_curves(e)
    if cv:
        from . import sectionshape as SS
        return SS.box_of(e["pts"], cv)
    xs = [float(p[0]) for p in e["pts"]]
    ys = [float(p[1]) for p in e["pts"]]
    return min(xs), min(ys), max(xs), max(ys)


def poly_ctrl_world(e: dict) -> list:
    """A «poly» piece's CONTROL corners in plan (as stored: its own
    winding; anti-clockwise when it has curves)."""
    return _to_plan(e, e["pts"])


def poly_world(e: dict) -> list:
    """A «poly» piece's outline in plan, as built: its corners (as stored:
    its own winding) — its curves, if any, in fine steps."""
    return _to_plan(e, poly_local(e))


def poly_area(e: dict) -> float:
    """A «poly» piece's area, exact (its arcs: circular sectors and
    segments, never the fine steps)."""
    cv = poly_curves(e)
    if cv:
        return abs(CV.area(e["pts"], cv))
    return abs(_area([(float(p[0]), float(p[1])) for p in e["pts"]]))


def outline_ctrl(e: dict) -> list:
    """The corners the grips hold, counter-clockwise, in plan: a «poly»
    piece's control corners; else its outline as built (a rectangle, a
    square pad, a round column's 24 sides)."""
    if is_poly(e):
        if poly_curves(e):                  # (anti-clockwise, as stored)
            return poly_ctrl_world(e)
        return _ccw(poly_ctrl_world(e))
    if e.get("type") == "footing":
        return pad_outline(e)
    return column_outline(e, 0.0)


def inset(loop, d: float) -> list:
    """A counter-clockwise outline moved ``d`` in on every side (mitred
    corners: each face exactly ``d`` off its own)."""
    n = len(loop)
    if d == 0.0 or n < 3:
        return list(loop)
    lines = []
    for i in range(n):
        p, q = loop[i], loop[(i + 1) % n]
        L = math.dist(p, q) or 1.0
        u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        nl = (-u[1], u[0])                      # the inside (on the left)
        lines.append(((p[0] + nl[0] * d, p[1] + nl[1] * d), u))
    out = []
    for i in range(n):
        (p1, u1), (p2, u2) = lines[i - 1], lines[i]
        den = u1[0] * u2[1] - u1[1] * u2[0]
        if abs(den) < 1e-9:                     # on one line: moved across
            out.append(p2)
            continue
        k = ((p2[0] - p1[0]) * u2[1] - (p2[1] - p1[1]) * u2[0]) / den
        out.append((p1[0] + u1[0] * k, p1[1] + u1[1] * k))
    return out


def _segs_cross(a, b, c, d) -> bool:
    def side(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)
    s1, s2 = side(a, b, c), side(a, b, d)
    s3, s4 = side(c, d, a), side(c, d, b)
    if s1 * s2 < 0 and s3 * s4 < 0:
        return True
    return False


def poly_why(pts, curves=None) -> str | None:
    """Why an outline can't be a column's / a pad's (None = it can): three
    corners at least, sides that don't cross, 5 × 5 cm at least — and,
    with ``curves`` (the shape editor), sectionshape.why_not's checks."""
    cv = CV.clean(curves) if curves else None
    if cv and (cv["r"] or cv["arc"]):
        from . import sectionshape as SS
        return SS.why_not({"ctrl": [[float(p[0]), float(p[1])]
                                    for p in pts or ()], "curves": cv})
    pts = [tuple(map(float, p)) for p in pts or ()]
    if len(pts) < 3:
        return "An outline needs three corners at least"
    n = len(pts)
    for i in range(n):
        if math.dist(pts[i], pts[(i + 1) % n]) < 0.005:
            return "Two corners on top of each other"
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue                         # neighbours (the last one)
            if _segs_cross(a, b, pts[j], pts[(j + 1) % n]):
                return "The sides would cross"
    if abs(_area(pts)) < POLY_MIN_AREA:
        return "Too small — 5 × 5 cm at least"
    return None


def poly_record(e: dict, world: list, keep_xy: bool = True,
                curves=None) -> dict:
    """``e`` (a column / a pad) with the outline ``world`` (plan points):
    ``shape: poly``, its corners in its own frame (its angle kept), its box
    as ``w``, ``d``. ``keep_xy``: off its insertion point as it is; else
    off the outline's centroid. ``curves`` on those corners (the shape
    editor) — none: it has none (a new outline is a straight one)."""
    r = dict(e)
    r.pop("curves", None)
    if not keep_xy or "x" not in r:
        cx, cy = centroid(world)
        r["x"], r["y"] = round(cx, 4), round(cy, 4)
    x, y = float(r["x"]), float(r["y"])
    a = math.radians(float(r.get("angle", 0.0)))
    ca, sa = math.cos(a), math.sin(a)
    loc = []
    for p in world:
        dx, dy = p[0] - x, p[1] - y
        # (to the micron: the exact corner stays exact)
        loc.append([round(dx * ca + dy * sa, 6), round(-dx * sa + dy * ca, 6)])
    cv = CV.clean(curves) if curves else None
    if cv and (cv["r"] or cv["arc"]):
        from . import sectionshape as SS
        loc, cv = SS.ccw(loc, cv)           # (curves: anti-clockwise)
        r["curves"] = cv
    r["pts"] = loc
    r["shape"] = "poly"
    r["anchor"] = "centre"
    x0, y0, x1, y1 = poly_box(r)            # (its box: as built, exact)
    xs, ys = (x0, x1), (y0, y1)
    if r.get("type") == "footing":           # (a pad's «d» is its depth)
        r["w"] = round(max(max(xs) - min(xs), max(ys) - min(ys)), 4)
    else:
        r["w"] = round(max(xs) - min(xs), 4)
        r["d"] = round(max(ys) - min(ys), 4)
    return r


def poly_sized(e: dict, key: str, v: float) -> dict:
    """A «poly» piece given another width (``key`` "w") or depth ("d") —
    the bar, the window: its corners stretched along its own axes from its
    box's middle (the box, and so its place, stays centred)."""
    loc = [tuple(map(float, p)) for p in e["pts"]]
    i = 0 if key == "w" else 1
    bx = poly_box(e)                         # (its box as built, exact)
    lo, hi = bx[i], bx[i + 2]
    if hi - lo < 1e-9 or v <= 0:
        return dict(e)
    k, m = float(v) / (hi - lo), (hi + lo) / 2
    cv = poly_curves(e)
    if cv:                                   # its curves stretched with it
        from . import sectionshape as SS
        sh = [[p[0] - (m if not i else 0.0), p[1] - (m if i else 0.0)]
              for p in loc]
        got = SS.scaled({"ctrl": sh, "curves": cv}, 1.0 if i else k,
                        k if i else 1.0)
        if got is None:                      # (it no longer fits: as it is)
            return dict(e)
        pts = [[round(p[0] + (m if not i else 0.0), 6),
                round(p[1] + (m if i else 0.0), 6)] for p in got["ctrl"]]
        return dict(e, pts=pts, curves=got["curves"],
                    **{key: round(float(v), 4)})
    pts = [[round(p[0] if i else m + (p[0] - m) * k, 6),
            round(m + (p[1] - m) * k if i else p[1], 6)] for p in loc]
    return dict(e, pts=pts, **{key: round(float(v), 4)})


# ---- a column's section from its options (the bar, the Library's cards) -----
def column_section(o: dict) -> dict:
    """What the options (``section`` + ``w`` / ``d`` + a shaped one's
    ``pts`` / ``curves``) make of a column's record: its shape and size.
    A shaped one the Lite can't make, or a broken one: its box."""
    if o.get("section") == "poly":
        from . import edition
        pts, cv = o.get("pts"), o.get("curves") or None
        try:
            good = not edition.lite() and bool(pts) \
                and poly_why(pts, cv) is None
        except (TypeError, ValueError, KeyError, IndexError):
            good = False
        if good:
            r = {"shape": "poly", "pts": [list(map(float, p)) for p in pts],
                 "anchor": "centre"}
            if cv:
                r["curves"] = CV.clean(cv)
            x0, y0, x1, y1 = poly_box(r)
            return dict(r, w=round(x1 - x0, 4), d=round(y1 - y0, 4))
        return {"shape": "rect", "w": o["w"], "d": o["d"],
                "anchor": o["anchor"]}
    rnd = o["section"] == "round"
    return {"shape": o["section"], "w": o["w"],
            "d": o["w"] if rnd else o["d"], "anchor": o["anchor"]}


def column_pick(o: dict, changes: dict) -> None:
    """The options take another section (a card's, the bar's, a selected
    column's): a shaped one keeps the size the plain ones had for when
    they come back; a plain one has no outline."""
    was, now = o.get("section"), changes.get("section", o.get("section"))
    if now == "poly" and was != "poly":
        o["_wd"] = (o["w"], o["d"])
    o.update(changes)
    if now != "poly":
        o["pts"] = o["curves"] = None
        if was == "poly" and "w" not in changes and o.get("_wd"):
            o["w"], o["d"] = o["_wd"]
        o.pop("_wd", None)


def column_stretch(o: dict, key: str, v: float) -> None:
    """The options' shaped section given another width / depth."""
    r = poly_sized(dict(column_section(o), x=0.0, y=0.0), key, float(v)) \
        if o.get("pts") else {}
    if r.get("pts"):
        o.update(pts=r["pts"], curves=r.get("curves"))
        got = column_section(o)
        o.update(w=got["w"], d=got["d"])


def column_carded(e: dict, ch: dict) -> dict:
    """A column that takes a card's section: no outline left of the one it
    had, its middle where it was."""
    r = dict(e, **{k: ([list(p) for p in v] if k == "pts" and v else v)
                   for k, v in ch.items()})
    if not is_poly(r):
        r.pop("pts", None)
    if not is_poly(r) or not r.get("curves"):
        r.pop("curves", None)
    if not is_poly(e) and not is_poly(r):
        return r
    if is_poly(e):
        x0, y0, x1, y1 = poly_box(e)
        mid = _to_plan(e, [((x0 + x1) / 2, (y0 + y1) / 2)])[0]
    else:
        mid = column_centre(e)
    r.update(x=round(mid[0], 4), y=round(mid[1], 4), anchor="centre")
    r.pop("fit", None)
    if is_poly(r) and r.get("hollow") and why_not(r):
        r.pop("hollow")              # (no tube in a steel section's web)
    return r


def poly_to_rect(e: dict) -> dict:
    """«Back to rectangle»: the box round its outline, in its own frame —
    where the outline was (a pad: square, its larger side)."""
    if not is_poly(e):
        return dict(e)
    x0, y0, x1, y1 = poly_box(e)             # (its box as built, exact)
    xs, ys = (x0, x1), (y0, y1)
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    a = math.radians(float(e.get("angle", 0.0)))
    r = {k: v for k, v in e.items() if k not in ("pts", "curves")}
    r["x"] = round(float(e["x"]) + mx * math.cos(a) - my * math.sin(a), 4)
    r["y"] = round(float(e["y"]) + mx * math.sin(a) + my * math.cos(a), 4)
    r["anchor"] = "centre"
    if e.get("type") == "footing":
        r.pop("shape", None)
        r["w"] = round(max(max(xs) - min(xs), max(ys) - min(ys)), 4)
    else:
        r["shape"] = "rect"
        r["w"] = round(max(xs) - min(xs), 4)
        r["d"] = round(max(ys) - min(ys), 4)
    return r


def centroid(pts) -> tuple:
    """The area's centre of an outline (its corners' mean if flat)."""
    a = _area(pts)
    if abs(a) < 1e-12:
        return (sum(p[0] for p in pts) / len(pts),
                sum(p[1] for p in pts) / len(pts))
    cx = cy = 0.0
    for p, q in zip(pts, list(pts[1:]) + [pts[0]]):
        k = p[0] * q[1] - q[0] * p[1]
        cx += (p[0] + q[0]) * k
        cy += (p[1] + q[1]) * k
    return (cx / (6 * a), cy / (6 * a))


def column_outline(c: dict, shrink: float = SHRINK) -> list:
    """The column's section in plan, counter-clockwise."""
    if is_poly(c):
        return inset(_ccw(poly_world(c)), shrink)
    x, y = float(c["x"]), float(c["y"])
    w = float(c["w"]) - 2 * shrink
    if c.get("shape") == "round":
        r = w / 2.0
        return [(x + r * math.cos(2 * math.pi * k / ROUND_SEGS),
                 y + r * math.sin(2 * math.pi * k / ROUND_SEGS))
                for k in range(ROUND_SEGS)]
    d = float(c["d"]) - 2 * shrink
    ang = math.radians(float(c.get("angle", 0.0)))
    # (x, y) is the column's insertion point: its centre, a corner or a
    # side's middle (``anchor``) — the section's middle sits off it
    ax, ay = ANCHORS.get(c.get("anchor", "centre"), (0, 0))
    W, D = float(c["w"]), float(c["d"])
    mx, my = x - ax * W / 2, y - ay * D / 2
    pts = [(mx - w / 2, my - d / 2), (mx + w / 2, my - d / 2),
           (mx + w / 2, my + d / 2), (mx - w / 2, my + d / 2)]
    return [_rot(p, (x, y), ang) for p in pts]


def column_holes(c: dict) -> list:
    """A TUBE's inside (its form, sectionlib.py — phase 4), as walls.solid
    takes a hole (clockwise): its outline moved in by its wall — [] for a
    solid column."""
    from . import sectionlib as SL
    t = SL.hollow(c)
    if t <= 0:
        return []
    ins = SL.inner(column_outline(c, 0.0), t)
    return [list(reversed(ins))] if ins else []


#: the insertion points of a rectangular column: (−1|0|1 across, along)
#: — «corner» (older files) is the lower left one
ANCHORS = {"centre": (0, 0), "sw": (-1, -1), "corner": (-1, -1),
           "s": (0, -1), "se": (1, -1), "e": (1, 0), "ne": (1, 1),
           "n": (0, 1), "nw": (-1, 1), "w": (-1, 0)}


def column_centre(c: dict):
    """Where the column's axis is (off-centre insertion: the section's
    middle; a shaped one: its outline's centroid)."""
    if is_poly(c):
        return centroid(poly_world(c))
    if c.get("anchor", "centre") == "centre" or c.get("shape") == "round":
        return (float(c["x"]), float(c["y"]))
    pts = column_outline(c, 0.0)
    return (sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4)


def pad_outline(f: dict) -> list:
    if is_poly(f):
        return _ccw(poly_world(f))
    x, y, w = float(f["x"]), float(f["y"]), float(f["w"])
    ang = math.radians(float(f.get("angle", 0.0)))
    pts = [(x - w / 2, y - w / 2), (x + w / 2, y - w / 2),
           (x + w / 2, y + w / 2), (x - w / 2, y + w / 2)]
    return [_rot(p, (x, y), ang) for p in pts]


def _ccw(loop):
    a = 0.5 * sum(p[0] * q[1] - q[0] * p[1]
                  for p, q in zip(loop, loop[1:] + loop[:1]))
    return list(loop) if a >= 0 else list(reversed(loop))


def as_wall(e: dict, width_key: str = "w", shrink: float = SHRINK) -> dict:
    """A beam or a strip footing, as a centre-aligned «wall» — the walls
    engine joins them (L, T, X) exactly as it joins walls."""
    rec = {"id": e["id"], "name": e.get("name", ""),
           "kind": "arc" if e.get("m") else "line",
           "a": list(e["a"]), "b": list(e["b"]),
           "t": float(e[width_key]) - 2 * shrink, "align": "centre",
           "side": 1}
    if e.get("m"):
        rec["m"] = list(e["m"])
    return rec


def why_not(e: dict) -> str | None:
    """Why an element can't be built (None = it can)."""
    t = e.get("type")
    try:
        if t == "column":
            if e.get("shape") == "poly":
                why = poly_why(e.get("pts"), e.get("curves"))
                if why:
                    return why
            elif float(e["w"]) < 0.05 or (e.get("shape") != "round"
                                          and float(e["d"]) < 0.05):
                return "A column needs a section of 5 cm at least"
            # its form: a tube, narrowing (sectionlib.py, phase 4)
            if any(k in e for k in ("hollow", "tp", "ent")):
                from . import sectionlib as SL
                return SL.why_form(e, column_outline(e, 0.0))
        elif t == "beam":
            if float(e["w"]) < 0.05 or float(e["h"]) < 0.05:
                return "A beam needs a width and a height"
            if math.dist(e["a"], e["b"]) < max(float(e["w"]), 0.1):
                return "Too short for a beam"
            why = BS.why_shape(e)
            if why:      # (curved, inclined, its section, its side: phase 2)
                return why
        elif t == "slab":
            if len(e["corners"]) < 3 or float(e["t"]) < 0.02:
                return "A slab needs three corners and a thickness"
            if abs(_area(e["corners"])) < 0.05:
                return "Too small for a slab"
        elif t == "footing":
            if e.get("kind") == "pad" and e.get("shape") == "poly":
                why = poly_why(e.get("pts"), e.get("curves"))
                if why:
                    return why
            if float(e["w"]) < 0.1 or float(e["d"]) < 0.05:
                return "A footing needs a width and a depth"
            if e.get("kind") == "strip" and math.dist(e["a"], e["b"]) < 0.1:
                return "Too short for a footing"
        elif t == "roof" and e.get("kind") == "canopy":
            # a CANOPY (R4): 30 cm by 30 cm at least, 0° to 15° (its own
            # rules — canopy.clean)
            if len(e["corners"]) != 4 or abs(_area(e["corners"])) < 0.09:
                return "Too small — at least 30 cm"
        elif t == "roof":
            if len(e["corners"]) < 3 or abs(_area(e["corners"])) < 1.0:
                return "Too small for a roof"
            if e.get("kind") != "flat" and not \
                    5.0 <= float(e["slope"]) <= 75.0:
                return "A pitched roof needs a slope of 5° to 75°"
            if e.get("kind") == "hidden" and len(e["corners"]) == 4:
                _c, _u, ha, _v, hb = rect_frame(e["corners"])
                room = min(ha, hb) - float(e.get("pt", 0.15))
                need = float(e.get("gutter", 0.30)) * (
                    2 if int(e.get("slopes", 2)) == 2 else 1) / 2 + 0.30
                if room < need:
                    return "Too narrow for a hidden roof (its parapet and " \
                           "gutter take the room)"
        elif t == "ramp":                  # a «Building element» (ramps.py)
            from .ramps import why_not as ramp_why
            return ramp_why(e)
        elif t == "stair":                 # a «Building element» (stairs.py)
            from .stairs import why_not as stair_why
            return stair_why(e)
        elif t == "guard":                 # a «Building element» (guards.py)
            try:
                from .guards import why_not as guard_why
            except ImportError:            # the Lite: Pro only
                return "Low walls & guards are in ArchXQ IT Pro"
            return guard_why(e)
        elif t == "glazing":               # a «Building element» (glazing.py)
            try:
                from .glazing import why_not as glazing_why
            except ImportError:            # the Lite: Pro only
                return "Grids are in ArchXQ IT Pro"
            return glazing_why(e)
        elif t == "drapery":               # Interior ▸ Curtains (interior.py)
            from .interior import why_not as drape_why
            return drape_why(e)
        elif t == "fceiling":              # Interior ▸ Ceilings (ceilings.py)
            from .ceilings import why_not as ceiling_why
            return ceiling_why(e)
        elif t == "street":              # «Surroundings» (streets.py)
            try:
                from .streets import why_not as street_why
            except ImportError:            # the Lite: Pro only
                return "Streets are in ArchXQ IT Pro"
            return street_why(e)
        elif t == "profile":             # Tools ▸ Along a path (along.py)
            try:
                from .along import why_not as along_why
            except ImportError:            # the Lite: Pro only
                return "Profiles along a path are in ArchXQ IT Pro"
            return along_why(e)
        elif t == "copy":                # Tools ▸ Along a path (copies.py)
            try:
                from .copies import why_not as copy_why
            except ImportError:            # the Lite: Pro only
                return "Copies along a path are in ArchXQ IT Pro"
            return copy_why(e)
        elif t == "shaped":              # «Adopt as it is» (shaped.py)
            from .shaped import why_not as shaped_why
            return shaped_why(e)
        elif t == "panel":               # a «Pattern panel» (P3 D6)
            from .patternface import why_not as panel_why
            return panel_why(e)
        else:
            return "Unknown element"
    except (KeyError, TypeError, ValueError):
        return "Incomplete element"
    return None


def _area(pts) -> float:
    return 0.5 * sum(p[0] * q[1] - q[0] * p[1]
                     for p, q in zip(pts, list(pts[1:]) + [pts[0]]))


# ---- structure INSIDE the walls (the usual case — his rule, 2026-10-03) ---------------
FIT_TOL = 0.02          # m past a wall's face that still counts as on it


def _gridded(w: dict) -> bool:
    """A GRID wall (gridwall.py, 12/11/2026): it stands between the
    columns and under the beams — they are never inside it."""
    return bool(w.get("gw")) and not w.get("cw")


def _pattern_of(w: dict):
    """patternwall — when the wall has a pattern it takes (None in the
    Lite: a Pro file's patterned wall is built there as a plain wall)."""
    if not w.get("pattern"):
        return None
    try:
        from . import patternwall as PW
    except ImportError:
        return None
    if PW.of(w) is None or PW.fits(w):
        return None
    return PW


def _arc_pierced(piece: dict, seg, ops: list, z0: float, b: float,
                 top: float) -> list:
    """A CURVED wall's plan piece raised (``W.solid``) — its pattern's
    voids cut through it round the arc (patternwall.arc_solid, P3 D1,
    30/11/2026): a curved wall takes no other opening."""
    rs = [(float(o["pos"]) - float(o["w"]) / 2,
           float(o["pos"]) + float(o["w"]) / 2,
           z0 + float(o.get("sill", 0.0)),
           z0 + float(o.get("sill", 0.0)) + float(o["h"]))
          for o in ops if str(o.get("id", "")).startswith("pattern:")]
    if rs:
        try:
            from . import patternwall as PW
            return PW.arc_solid(piece, seg, rs, b, top)
        except ImportError:                 # (the Lite: no patterns)
            pass
    return W.solid(piece, b, top)


def _grid_mod():
    """gridwall (the Pro's) — None in the Lite: a grid wall from a Pro file
    is built there as a plain wall."""
    try:
        from . import gridwall
    except ImportError:
        return None
    return gridwall


def _grid_marked(doc: dict, w: dict, lid: str, z0: float, li: dict,
                 got: dict, info: dict | None = None) -> dict:
    """A grid wall with what it reads (its level's columns and beams —
    ``_gw``), read once per level into ``got``; any other wall as it is.
    ``info``: the levels' (a column's base / capital notches the grid)."""
    if not _gridded(w):
        return w
    GX = _grid_mod()
    if GX is None:
        return w
    if lid not in got:
        got[lid] = GX.context(doc, lid, z0, li, info)
    return dict(w, _gw=got[lid])


def grid_reads(doc: dict, elevations) -> list:
    """Every grid wall with what ``gridwall`` reads of it, as ``build``
    gives it: [(wall, plan pieces, z0, foot, top, its openings fitted,
    its level's columns and beams)] — for its areas (the quantities) and
    its windows' symbols (an elevation). The Lite: none."""
    GX = _grid_mod()
    if GX is None or not any(_gridded(w) for w in doc.get("walls") or []):
        return []
    info = levels_info(doc, elevations)
    ops_all = doc.get("openings") or []
    out = []
    for lid, li in info.items():
        mine = [w for w in doc["walls"] if w["level"] == lid]
        if not any(_gridded(w) for w in mine):
            continue
        plans, _found = W.corners(mine)
        ctx = GX.context(doc, lid, li["z0"], li, info)
        z0 = li["z0"]
        for w in mine:
            pcs = plans.get(w["id"])
            if not _gridded(w) or not pcs:
                continue
            b = z0 + float(w.get("base", 0.0))
            top = li["under"] if w.get("height", "level") == "level" \
                else z0 + float(w["height"])
            if W.top_of(w) is not None:      # (its own top: wall_parts')
                w = dict(w, _span=W.clear_span(w, pcs))
                top = max(top, z0 + W.top_peak(W.top_of(w)))
            ops = [f for f in (fitted(o, w, ops_all, top - z0)
                               for o in ops_all if o.get("wall") == w["id"])
                   if f is not None]
            out.append((w, pcs, z0, b, top, ops, ctx))
    return out


def _drop_walls(mine: list[dict]) -> list[dict]:
    """The walls that may go down through their slab (wall_drops) — a
    grid wall stands ON its floor (the slab runs under it; its rows and
    a door in it are measured from there)."""
    if not any(_gridded(w) for w in mine):
        return mine
    GX = _grid_mod()
    if GX is None:
        return mine
    return [w for w in mine if GX.of(w) is None]


def _walls_at(p, walls: list[dict]) -> list[tuple]:
    """[(wall, centre seg, fraction)] of the walls whose body holds p."""
    out = []
    for w in walls:
        if W.why_not(w) is not None:
            continue
        if _gridded(w):
            continue      # (a grid wall stops at a column: never holds it)
        s = W.centre(w)
        f, off = s.project(p)
        if (W.is_closed(w) or -1e-6 <= f <= 1 + 1e-6) \
                and abs(off) <= float(w["t"]) / 2 + FIT_TOL:
            out.append((w, s, f % 1.0 if W.is_closed(w) else f))
    return out


def _clip_half(poly, q, n, h):
    """The part of a convex outline with n·(p − q) ≤ h."""
    out = []
    k = len(poly)
    for i in range(k):
        a, b = poly[i], poly[(i + 1) % k]
        da = n[0] * (a[0] - q[0]) + n[1] * (a[1] - q[1]) - h
        db = n[0] * (b[0] - q[0]) + n[1] * (b[1] - q[1]) - h
        if da <= 0:
            out.append(a)
        if (da < 0 < db) or (db < 0 < da):
            f = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    return out


def _strips_meet(p, strips) -> list:
    """Where the walls' bands all overlap (each: a point on its centre, its
    way, its thickness) — a convex outline round p, counter-clockwise."""
    R = 50.0
    poly = [(p[0] - R, p[1] - R), (p[0] + R, p[1] - R), (p[0] + R, p[1] + R),
            (p[0] - R, p[1] + R)]
    for q, u, t in strips:
        n = (-u[1], u[0])
        poly = _clip_half(poly, q, n, t / 2)
        poly = _clip_half(poly, q, (-n[0], -n[1]), t / 2)
        if len(poly) < 3:
            return []
    return poly


def _arms(here) -> list:
    """The walls leaving the meeting: [(way out, a point on its centre,
    its thickness)] — a wall running THROUGH it gives two."""
    tmax = max(float(w["t"]) for w, _s, _f in here)
    out = []
    for w, s, f in here:
        t = float(w["t"])
        ff = min(max(f, 0.0), 1.0)
        q, u = s.at(ff), s.tangent(ff)
        closed = W.is_closed(w)
        near0 = not closed and f * s.L <= tmax + W.JOIN_TOL
        near1 = not closed and (1.0 - f) * s.L <= tmax + W.JOIN_TOL
        if not near1:                          # it goes on, a → b
            out.append((u, q, t))
        if not near0:                          # it goes on, b → a
            out.append(((-u[0], -u[1]), q, t))
    return out


def _y_middle(p, here) -> list:
    """A true Y: the polygon the walls' mitres leave in the middle (as
    walls._y — each two neighbours' faces looking at each other); [] when
    two arms run (nearly) one way or meet too far."""
    arms = sorted(_arms(here), key=lambda a: math.atan2(a[0][1], a[0][0]))
    n = len(arms)
    if n < 3:
        return []
    tmax = max(a[2] for a in arms)
    pts = []
    for k in range(n):
        (u1, q1, t1), (u2, q2, t2) = arms[k], arms[(k + 1) % n]
        l1 = (q1[0] - u1[1] * t1 / 2, q1[1] + u1[0] * t1 / 2)   # its left
        r2 = (q2[0] + u2[1] * t2 / 2, q2[1] - u2[0] * t2 / 2)   # its right
        got = W._meet(("line", l1, u1), ("line", r2, u2))
        if not got or math.dist(got[0], p) > W.MITER_LIMIT * tmax:
            return []
        pts.append(tuple(got[0]))
    return _ccw(pts)


def joint_outline(p, here) -> list:
    """The EXACT meeting of the walls ``here`` (``_walls_at``) at p, in
    plan, counter-clockwise — what a column there fills (Stephan #106,
    12/11/2026: in any angle). Two ways (an L, a T, an X): where their
    bands overlap — a parallelogram; three ways or more (a Y): the middle
    their mitres leave. Never past the walls (clipped by them). [] if
    none."""
    dirs = []
    for w, s, f in here:
        u = s.tangent(min(max(f, 0.0), 1.0))
        if not any(abs(u[0] * v[1] - u[1] * v[0]) < 0.05 for v in dirs):
            dirs.append(u)
    if len(dirs) < 2:
        return []
    strips = [(s.at(min(max(f, 0.0), 1.0)), s.tangent(min(max(f, 0.0), 1.0)),
               float(w["t"])) for w, s, f in here]
    poly = _y_middle(p, here) if len(dirs) >= 3 else []
    if not poly:
        poly = _strips_meet(p, strips)
    if len(poly) < 3:
        return []
    try:                                       # never past the walls
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        plans = W.plan([w for w, _s, _f in here])
        body = unary_union([Polygon(pc["outer"], pc.get("holes") or [])
                            .buffer(0) for pcs in plans.values()
                            for pc in pcs])
        cand = Polygon(poly)
        if cand.difference(body).area > 1e-8:
            got = cand.intersection(body)
            if got.geom_type != "Polygon" or got.area < POLY_MIN_AREA:
                return []
            poly = list(got.simplify(1e-6).exterior.coords)[:-1]
    except Exception:  # noqa: BLE001 — (without shapely: the bands' own)
        pass
    out = []                                   # no point twice, no straight
    for q in poly:
        if not out or math.dist(out[-1], q) > 1e-7:
            out.append(tuple(q))
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 1e-7:
        out.pop()
    keep = []
    n = len(out)
    for i in range(n):
        a, b, c = out[i - 1], out[i], out[(i + 1) % n]
        if abs((b[0] - a[0]) * (c[1] - b[1])
               - (b[1] - a[1]) * (c[0] - b[0])) > 1e-10:
            keep.append(b)
    return _ccw(keep) if len(keep) >= 3 else []


def _as_rect(loop, u) -> tuple | None:
    """(w along u, d across, centre) when the outline is a rectangle turned
    with u; else None."""
    if len(loop) != 4:
        return None
    n = (-u[1], u[0])
    for i in range(4):
        a, b = loop[i], loop[(i + 1) % 4]
        L = math.dist(a, b)
        if L < 1e-9:
            return None
        e = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        if min(abs(e[0] * u[1] - e[1] * u[0]),
               abs(e[0] * n[1] - e[1] * n[0])) > 1e-7:
            return None                        # a side not along u / across
    su = [q[0] * u[0] + q[1] * u[1] for q in loop]
    sn = [q[0] * n[0] + q[1] * n[1] for q in loop]
    mu, mn = (max(su) + min(su)) / 2, (max(sn) + min(sn)) / 2
    return (max(su) - min(su), max(sn) - min(sn),
            (u[0] * mu + n[0] * mn, u[1] * mu + n[1] * mn))


def fit_column(c: dict, walls: list[dict]) -> dict:
    """A column standing on a wall goes INSIDE it: as thick as the wall,
    turned with it, on its centre line (its length along the wall kept).
    Where walls meet (an L, a T, an X, a Y, in any angle): the EXACT shape
    of their meeting (``joint_outline`` — Stephan #106, 12/11/2026):
    square walls of one thickness give the t × t square, of two
    thicknesses a t1 × t2 rectangle (D1: new columns only — the files
    keep theirs), any other angle a «poly». A round one: as thick as the
    thinnest. Off the walls: as it was drawn."""
    p = column_centre(c)
    here = _walls_at(p, walls)
    if not here:
        return dict(c, fit=False)
    # from here on its insertion point is its middle (an off-centre one —
    # a corner — moved there: it kept the corner's place before)
    c = dict(c, anchor="centre", fit=True, x=round(p[0], 4),
             y=round(p[1], 4))
    if c.get("shape") == "poly":               # fitted again: from scratch
        c["shape"] = "rect"
    c.pop("pts", None)
    c.pop("curves", None)
    dirs = []
    for w, s, f in here:
        u = s.tangent(f)
        if not any(abs(u[0] * v[1] - u[1] * v[0]) < 0.05 for v in dirs):
            dirs.append(u)
    t = min(float(w["t"]) for w, _s, _f in here)
    w0, s0, f0 = here[0]
    u = s0.tangent(f0)
    c["angle"] = round(math.degrees(math.atan2(u[1], u[0])), 3)
    if len(dirs) >= 2 and c.get("shape") != "round":   # walls meeting
        loop = joint_outline(p, here)
        if not loop:                           # (none found: the square)
            c.update(w=t, d=t)
            return c
        a = math.radians(c["angle"])
        rect = _as_rect(loop, (math.cos(a), math.sin(a)))
        if rect is not None:
            w_, d_, m = rect
            c.update(w=round(w_, 4), d=round(d_, 4), x=round(m[0], 4),
                     y=round(m[1], 4))
            return c
        return poly_record(c, loop, keep_xy=False)
    if len(dirs) >= 2:                         # a round one where they meet
        c.update(w=t, d=t)
        return c
    q = s0.at(min(max(f0, 0.0), 1.0))          # on one wall: in its line
    c.update(x=round(q[0], 4), y=round(q[1], 4),
             w=max(float(c["w"]), float(c.get("d", c["w"]))), d=t)
    if c.get("shape") == "round":
        c.update(w=t, d=t)
    return c


def fit_beam(b: dict, walls: list[dict]) -> dict:
    """A beam on the line of a wall (along all of it, or running past it
    into the next room) takes the wall's thickness — where the wall is,
    it hides in it; past it, it reads as a downstand beam of the same
    width."""
    ax, ay = b["a"]
    bx, by = b["b"]
    L = math.hypot(bx - ax, by - ay)
    if L < 1e-9:
        return dict(b, fit=False)
    u = ((bx - ax) / L, (by - ay) / L)
    best = None
    for w in walls:
        if W.why_not(w) is not None or w.get("kind", "line") != "line":
            continue
        if _gridded(w):
            continue      # (a grid wall stops UNDER the beam: never in it)
        s = W.centre(w)
        if abs(u[0] * s.u[1] - u[1] * s.u[0]) > 0.01:
            continue                             # not the same way
        f0, off0 = s.project(b["a"])
        f1, off1 = s.project(b["b"])
        tol = float(w["t"]) / 2 + FIT_TOL
        if abs(off0) > tol or abs(off1) > tol:
            continue                             # not on its line
        if max(f0, f1) < 0.0 or min(f0, f1) > 1.0:
            continue                             # beside it, not along it
        t = float(w["t"])
        best = t if best is None else min(best, t)
    if best is None:
        return dict(b, fit=False)
    return dict(b, w=best, fit=True)


# ---- derived from the walls ----------------------------------------------------------
def wall_corners(walls: list[dict]) -> list:
    """Where the level's walls MEET (corners, T, X) — on their centre
    lines, so a column there sits in the middle of the walls (an outside-
    aligned wall's drawn corner is its outer corner: a column there would
    hang half out)."""
    good = [w for w in walls if W.why_not(w) is None and not W.is_closed(w)]
    centres = [W.centre(w) for w in good]
    ends = []                                  # (drawn point, wall index)
    for i, w in enumerate(good):
        d = W.drawn(w)
        ends += [(d.at(0.0), i), (d.at(1.0), i)]
    groups: list = []
    for p, i in ends:
        for g in groups:
            if math.dist(g[0], p) <= W.JOIN_TOL:
                g[1].add(i)
                break
        else:
            groups.append([p, {i}])
    # an end on another wall's body is a corner too (a T)
    for g in groups:
        if len(g[1]) == 1:
            for j, s in enumerate(centres):
                if j in g[1]:
                    continue
                f, off = s.project(g[0])
                if 0.0 < f < 1.0 and abs(off) <= good[j]["t"] / 2 + W.BODY_TOL:
                    g[1].add(j)
    out = []
    for p, ids in groups:
        if len(ids) < 2:
            continue
        ids = sorted(ids)
        pt = None
        for a in ids:
            for b in ids:
                if b <= a or centres[a].kind != "line" \
                        or centres[b].kind != "line":
                    continue
                got = W._meet(("line", centres[a].p0, centres[a].u),
                              ("line", centres[b].p0, centres[b].u))
                if got and math.dist(got[0], p) <= max(
                        good[a]["t"], good[b]["t"]) + W.JOIN_TOL:
                    pt = got[0]
                    break
            if pt:
                break
        out.append(tuple(pt) if pt else tuple(p))
    return out


def inside_walls(walls: list[dict], union) -> list | None:
    """A slab's outline from the level's walls: the outer contour of all
    of them together (``union(polygons) → outer loop`` is the host's
    shapely, handed in). None without walls."""
    plans = W.plan([w for w in walls if W.why_not(w) is None])
    polys = [pc for pieces in plans.values() for pc in pieces]
    if not polys:
        return None
    loop = union(polys)
    if not loop or len(loop) < 3:
        return None
    return [[round(p[0], 4), round(p[1], 4)] for p in _ccw(loop)]


def inside_walls_all(walls: list[dict]) -> list:
    """Every block of the level's walls that closes a space — one outline
    each, its holes filled (his test, 2026-10-15: a Level 2 in two wings,
    4 m apart, got its slab under the bigger wing only). A wall standing on
    its own (its outline no bigger than the wall itself) is left out."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
    except ImportError:
        return []
    plans = W.plan([w for w in walls if W.why_not(w) is None])
    polys = []
    for pieces in plans.values():
        for pc in pieces:
            p = Polygon(pc["outer"], pc.get("holes") or [])
            polys.append(p if p.is_valid else p.buffer(0))
    if not polys:
        return []
    u = unary_union(polys).buffer(1e-4, join_style=2).buffer(
        -1e-4, join_style=2)
    out = []
    for g in sorted(getattr(u, "geoms", [u]), key=lambda g: -g.area):
        if g.is_empty or g.geom_type != "Polygon":
            continue
        filled = Polygon(g.exterior.coords)
        if filled.area < 1.5 * g.area:      # it closes nothing: a lone wall
            continue
        loop = list(filled.simplify(1e-4).exterior.coords)[:-1]
        if len(loop) >= 3:
            out.append([[round(p[0], 4), round(p[1], 4)] for p in _ccw(loop)])
    return out


def inside_frame_all(beams: list[dict], columns: list[dict]) -> list:
    """A level with no walls, only its frame (his test, 2026-10-30: 12
    columns and 17 beams, «nothing built»): the slab over each block of
    beams that closes a space, to the beams' outer faces — or, with no
    beams, round the columns (their outer faces, the outline round them)."""
    try:
        from shapely.geometry import LineString, MultiPolygon, Polygon
        from shapely.ops import unary_union
    except ImportError:
        return []
    def line(e):                 # (a curved one along its arc: phase 2)
        if not e.get("m"):
            return [e["a"], e["b"]]
        s = BS.centre(e)
        return [s.at(i / 32) for i in range(33)]
    polys = [LineString(line(e)).buffer(float(e["w"]) / 2,
                                        cap_style=3, join_style=2)
             for e in beams if math.dist(e["a"], e["b"]) > 1e-3]
    if polys:
        # beams drawn by hand meet a few mm off: closed over 2 cm, so the
        # slab has no specks of corners (his frame: 31 corners → 12)
        u = unary_union(polys).buffer(0.02, join_style=2).buffer(
            -0.02, join_style=2)
        need = 1.5                      # it closes nothing: a lone beam
    elif len(columns) >= 3:
        u = MultiPolygon([Polygon(column_outline(c, 0.0))
                          for c in columns]).convex_hull
        need = 0.0
    else:
        return []
    out = []
    for g in sorted(getattr(u, "geoms", [u]), key=lambda g: -g.area):
        if g.is_empty or g.geom_type != "Polygon":
            continue
        filled = Polygon(g.exterior.coords)
        if filled.area < need * g.area:
            continue
        loop = list(filled.simplify(0.005).exterior.coords)[:-1]
        if len(loop) >= 3:
            out.append([[round(p[0], 4), round(p[1], 4)] for p in _ccw(loop)])
    return out


def along_walls(walls: list[dict]) -> list[dict]:
    """Beams over the level's walls: on each wall's centre line, end to end
    — {"a", "b"} and, over a curved wall, its arc's middle «m» (phase 2 of
    the shape editor, 17/11/2026: a curved beam; a round wall, closed, is
    left out)."""
    out = []
    for w in walls:
        if W.why_not(w) is not None or W.is_closed(w):
            continue
        s = W.centre(w)
        rec = {"a": [round(s.at(0.0)[0], 4), round(s.at(0.0)[1], 4)],
               "b": [round(s.at(1.0)[0], 4), round(s.at(1.0)[1], 4)]}
        if s.kind == "arc":
            m = s.at(0.5)
            rec["m"] = [round(m[0], 4), round(m[1], 4)]
        out.append(rec)
    return out


def strips_under(walls: list[dict]) -> list[dict]:
    """Strip footings under the walls: on each wall's centre line (a
    curved wall's too)."""
    out = []
    for w in walls:
        if W.why_not(w) is not None or W.is_closed(w):
            continue
        s = W.centre(w)
        rec = {"a": [round(s.at(0.0)[0], 4), round(s.at(0.0)[1], 4)],
               "b": [round(s.at(1.0)[0], 4), round(s.at(1.0)[1], 4)]}
        if s.kind == "arc":
            m = s.at(0.5)
            rec["m"] = [round(m[0], 4), round(m[1], 4)]
        out.append(rec)
    return out


def footing_plans(struct: list[dict], lid: str) -> list[tuple]:
    """[(id, [loop…])] — the footings of level ``lid`` in plan, as built
    (pads square, strips joined like walls): what the plan draws dashed,
    hidden under the floor."""
    els = [e for e in struct if e["level"] == lid and e["type"] == "footing"
           and why_not(e) is None]
    out = [(f["id"], [pad_outline(f)]) for f in els if f.get("kind") == "pad"]
    strips = [e for e in els if e.get("kind") == "strip"]
    plans = W.plan([as_wall(e, shrink=0.0) for e in strips])
    for f in strips:
        out.append((f["id"], [pc["outer"] for pc in plans.get(f["id"], ())]))
    return out


def level_plan_loops(doc: dict, lid: str) -> list:
    """Every outline of level ``lid`` in plan — walls (joined), columns,
    beams, slabs, footings: what the GHOST of a level draws under the one
    worked on (Revit's underlay, ArchiCAD's ghost story)."""
    struct = doc.get("structure") or []
    loops = []
    walls = [w for w in doc.get("walls") or [] if w["level"] == lid]
    for pieces in W.plan(walls).values():
        for pc in pieces:
            loops.append(pc["outer"])
            loops += list(pc.get("holes") or [])
    els = [e for e in struct if e["level"] == lid and why_not(e) is None]
    for c in (e for e in els if e["type"] == "column"):
        loops.append(column_outline(c, 0.0))
        loops += column_holes(c)                # (a tube: its inside too)
    beams = [e for e in els if e["type"] == "beam"]
    for pieces in W.plan([as_wall(e, shrink=0.0) for e in beams]).values():
        loops += [pc["outer"] for pc in pieces]
    for s in (e for e in els if e["type"] == "slab"):
        loops.append([tuple(p) for p in s["corners"]])
        loops += [[tuple(p) for p in h] for h in s.get("holes") or []]
    for _fid, ls in footing_plans(struct, lid):
        loops += ls
    # ramps and stairs, their outline in plan (his screen, 2026-10-07: the
    # ghost of Basement 1 did not show its entrance ramps)
    rs = [e for e in els if e["type"] in ("ramp", "stair")]
    if rs:
        from . import model
        from . import ramps as R
        for r in rs:
            try:
                if r["type"] == "ramp":
                    zs, ze = R.heights(r, doc, model.elevations)
                    polys = R.footprints(r, zs, ze, R.length_of(r, zs, ze))
                else:
                    from . import stairs as ST
                    polys = ST.footprints(r, doc, model.elevations)
            except Exception:  # noqa: BLE001 — a ghost never breaks
                continue
            loops += [[tuple(p[:2]) for p in poly] for poly in polys]
    # the rest of the level too (his ask, 12/11: «the ghost is there to
    # break the rule — columns, beams, walls AND the stairs»): its low walls
    # and railings, its roofs' outlines
    for e in els:
        try:
            if e["type"] == "guard":
                from . import guards as GD             # (Pro)
                loops += [[tuple(p[:2]) for p in lp]
                          for lp in GD.plan_outline(e)]
            elif e["type"] == "roof" and len(e.get("corners") or ()) >= 3:
                loops.append([tuple(p[:2]) for p in e["corners"]])
        except Exception:  # noqa: BLE001 — a ghost never breaks (the Lite)
            continue
    return loops


def level_plan_marks(doc: dict, lid: str) -> list:
    """The ghost's LINES of level ``lid`` past its outlines, as [((x, y),
    (x, y))…]: a stair's treads, a stair's / ramp's walking line and arrow
    up, the glass grids' frames and muntins, a roof's hips and ridges (his
    ask, 12/11: a ghost stair was only rectangles — the ghost shows the
    whole level, so the floor above lines up with it)."""
    from . import model
    els = [e for e in doc.get("structure") or []
           if e["level"] == lid and why_not(e) is None]
    out = []
    z = None
    for e in els:
        try:
            t = e["type"]
            if t == "stair":
                from . import stairs as ST
                out += ST.plan_marks(e, doc, model.elevations)
            elif t == "ramp":
                from . import ramps as R
                out += R.plan_marks(e, doc, model.elevations)
            elif t == "glazing":
                from . import glazing as GZ            # (Pro)
                if z is None:
                    z = levels_info(doc, model.elevations)[lid]["z0"]
                out += GZ.plan_lines(e, doc, lambda _l, z=z: z)
            elif t == "roof":
                out += roof_plan_lines(e)
        except Exception:  # noqa: BLE001 — a ghost never breaks (the Lite)
            continue
    return [((float(a[0]), float(a[1])), (float(b[0]), float(b[1])))
            for a, b in out]


def rows_of(c: dict, columns: list) -> list:
    """The rows a column stands in («Select its row», his call,
    2026-10-09): the ids of its level's columns whose centres lie on the
    line through it along its width, or across it — within half its larger
    side. A row is two columns at least. No row is stored: it is read."""
    a = math.radians(float(c.get("angle", 0.0)))
    tol = max(float(c["w"]), float(c.get("d", c["w"]))) / 2
    out = []
    for u in ((math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))):
        ids = [o["id"] for o in columns
               if o["type"] == "column" and o["level"] == c["level"]
               and abs((float(o["x"]) - float(c["x"])) * u[1]
                       - (float(o["y"]) - float(c["y"])) * u[0]) <= tol]
        if len(ids) >= 2 and ids not in out:
            out.append(ids)
    return out


def push_inside(outline, pits, along=None) -> tuple:
    """(dx, dy) that brings a footing crossing an excavation's side back
    inside it, its face flush with the side — a boundary (eccentric)
    footing: on site it cannot reach past the retaining face (his call,
    2026-10-06). Only the pit its middle stands in; ``along`` (a unit
    vector) = only the sides parallel to it (a strip moves across)."""
    from . import plotgeo
    n = len(outline)
    c = (sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n)
    dx = dy = 0.0
    for poly in pits:
        if not plotgeo.inside_polygon(c, poly):
            continue
        area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1]
                   - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly)))
        sgn = 1.0 if area > 0 else -1.0          # counter-clockwise: +
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            L = math.dist(p, q)
            if L < 1e-9:
                continue
            u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
            if along is not None and abs(u[0] * along[1]
                                         - u[1] * along[0]) > 0.02:
                continue
            nout = (u[1] * sgn, -u[0] * sgn)
            ss = [(o[0] - p[0]) * u[0] + (o[1] - p[1]) * u[1] for o in outline]
            if max(ss) <= 0 or min(ss) >= L:      # beside this side, not on it
                continue
            ds = [(o[0] - p[0]) * nout[0] + (o[1] - p[1]) * nout[1]
                  for o in outline]
            over = max(ds)
            # (only a side it really CROSSES — part of it on each side of
            # the line: an L's re-entrant side, far off along its line, is
            # not «crossed» by a footing 8 m beyond it — 07/11/2026)
            if over > 1e-4 and min(ds) < 0:
                dx -= nout[0] * over
                dy -= nout[1] * over
        break
    return dx, dy


def strip_aligned(pts, closed: bool, w: float, pits,
                  how: str = "inside") -> list:
    """A drawn strip's line ``pts`` as the bar's Inside / Outside stands it
    (support #120, 25/11/2026; the footing row's rule of 07/11: by itself
    it is never pushed off its own line — «centre»): every stretch along an
    excavation's side that the strip would cross (its middle on the side,
    or less than half its width off it) moved inside the pit (outside it),
    its face flush with the side. Its corners meet again. The other
    stretches, and off a pit: as drawn."""
    pts = [[float(p[0]), float(p[1])] for p in pts]
    if len(pts) < 2 or not pits or w <= 0 or how not in ("inside",
                                                         "outside"):
        return pts
    h = w / 2
    to = h if how == "inside" else -h
    closed = bool(closed) and len(pts) > 2
    n = len(pts)
    segs = [(pts[i], pts[(i + 1) % n]) for i in range(n if closed else n - 1)]

    def side_of(a, b):
        """The line it goes on, inside the pit (a point, its direction) —
        or None: not along a pit's side."""
        L = math.dist(a, b)
        if L < 1e-6:
            return None
        for poly in pits:
            m = len(poly)
            area = sum(poly[i][0] * poly[(i + 1) % m][1]
                       - poly[(i + 1) % m][0] * poly[i][1] for i in range(m))
            sgn = 1.0 if area > 0 else -1.0
            for i in range(m):
                p, q = poly[i], poly[(i + 1) % m]
                side = math.dist(p, q)
                if side < 1e-6:
                    continue
                u = ((q[0] - p[0]) / side, (q[1] - p[1]) / side)
                ni = (-u[1] * sgn, u[0] * sgn)           # into the pit
                sa, sb = ((e[0] - p[0]) * ni[0] + (e[1] - p[1]) * ni[1]
                          for e in (a, b))
                if min(sa, sb) < -h - 1e-4 or max(sa, sb) > h + 1e-4 \
                        or abs(sa - sb) > 0.02 * L:
                    continue            # off the side, or running away
                ta, tb = ((e[0] - p[0]) * u[0] + (e[1] - p[1]) * u[1]
                          for e in (a, b))
                if min(max(ta, tb), side) - max(min(ta, tb), 0.0) < 0.5 * L:
                    continue                     # beside this side, not on it
                return (p[0] + ni[0] * to, p[1] + ni[1] * to), u
        return None
    got = [side_of(a, b) for a, b in segs]
    if not any(got):
        return pts

    def line(k):
        a, b = segs[k]
        if got[k] is not None:
            return got[k]
        L = math.dist(a, b) or 1.0
        return (a[0], a[1]), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    out = []
    for i, p in enumerate(pts):
        k1 = i - 1 if i else (len(segs) - 1 if closed else None)
        k2 = i if i < len(segs) else None
        ks = [k for k in (k1, k2) if k is not None]
        if not any(got[k] is not None for k in ks):
            out.append(p)
            continue
        if len(ks) == 2:
            (o1, u1), (o2, u2) = line(ks[0]), line(ks[1])
            den = u1[0] * u2[1] - u1[1] * u2[0]
            if abs(den) > 0.05:                  # the corner meets again
                t = ((o2[0] - o1[0]) * u2[1] - (o2[1] - o1[1]) * u2[0]) / den
                out.append([o1[0] + u1[0] * t, o1[1] + u1[1] * t])
                continue
        k = next(k for k in ks if got[k] is not None)
        # (a free end: as far along the side as it was drawn)
        o, u = got[k]
        t = (p[0] - o[0]) * u[0] + (p[1] - o[1]) * u[1]
        out.append([o[0] + u[0] * t, o[1] + u[1] * t])
    return [[round(x, 4), round(y, 4)] for x, y in out]


ROW_GAP = 8.5           # m — columns further apart are not one row


def strips_under_columns(cols: list[dict], width: float,
                         pits=()) -> list[dict]:
    """Strip footings under the ROWS of columns (his ask, 2026-10-06: the
    columns along an excavation share one continuous footing, which the
    retaining wall later stands on too). A row = 2+ columns on one line
    (within half a strip — a corner column a few cm off still counts),
    none more than ROW_GAP from the next. Each strip runs end column to
    end column, half its width past them; an end near another row's line
    stops ON it, so the strips meet in clean corners. [{"a", "b", "w"}]"""
    pts = [column_centre(c) for c in cols]
    if len(pts) < 2:
        return []
    dirs = set()
    for c in cols:
        a = float(c.get("angle", 0.0)) % 180.0
        for d in (a, (a + 90.0) % 180.0):
            dirs.add(round(d * 2) / 2 % 180.0)        # to ½°
    tol = width / 2
    lines = []          # (u, n, t, s0, s1, w)
    for d in sorted(dirs):
        r = math.radians(d)
        u, n = (math.cos(r), math.sin(r)), (-math.sin(r), math.cos(r))
        st = sorted(((p[0] * n[0] + p[1] * n[1], p[0] * u[0] + p[1] * u[1], k)
                     for k, p in enumerate(pts)))
        groups, cur = [], [st[0]]
        for e in st[1:]:
            if e[0] - cur[-1][0] <= tol:
                cur.append(e)
            else:
                groups.append(cur)
                cur = [e]
        groups.append(cur)
        for g in groups:
            g = sorted(g, key=lambda e: e[1])
            runs, run = [], [g[0]]
            for e in g[1:]:
                if e[1] - run[-1][1] <= ROW_GAP:
                    run.append(e)
                else:
                    runs.append(run)
                    run = [e]
            runs.append(run)
            for run in runs:
                if len(run) < 2:
                    continue
                ts = sorted(e[0] for e in run)
                t = ts[len(ts) // 2]                  # the row's own line
                w = max([width] + [min(float(cols[e[2]]["w"]),
                                       float(cols[e[2]]["d"])) + 0.20
                                   for e in run])
                if pits:          # along a pit's side: flush inside it
                    s0, s1 = run[0][1], run[-1][1]
                    rect = [(n[0] * tt + u[0] * ss, n[1] * tt + u[1] * ss)
                            for tt, ss in ((t - w / 2, s0), (t + w / 2, s0),
                                           (t + w / 2, s1), (t - w / 2, s1))]
                    sx, sy = push_inside(rect, pits, along=u)
                    t += sx * n[0] + sy * n[1]
                lines.append([u, n, t, run[0][1], run[-1][1], w])
    # the same row found from two directions (a square grid): once
    seen, uniq = set(), []
    for ln in lines:
        key = (round(ln[1][0], 3), round(ln[1][1], 3), round(ln[2], 2),
               round(ln[3], 2), round(ln[4], 2))
        if key not in seen:
            seen.add(key)
            uniq.append(ln)
    out = []
    for i, (u, n, t, s0, s1, w) in enumerate(uniq):
        ends = []
        for s, sign in ((s0, -1.0), (s1, 1.0)):
            p = (n[0] * t + u[0] * s, n[1] * t + u[1] * s)
            best = None
            for j, (u2, n2, t2, a2, b2, w2) in enumerate(uniq):
                den = u[0] * n2[0] + u[1] * n2[1]
                if j == i or abs(den) < 0.2:          # parallel: no corner
                    continue
                k = (t2 - (p[0] * n2[0] + p[1] * n2[1])) / den
                x = (p[0] + u[0] * k, p[1] + u[1] * k)
                s2 = x[0] * u2[0] + x[1] * u2[1]
                if abs(k) <= ROW_GAP and a2 - w2 <= s2 <= b2 + w2 \
                        and (best is None or abs(k) < abs(best[0])):
                    best = (k, x)
            if best is not None:                      # meets that row
                ends.append(best[1])
            else:                                     # half a strip past
                ends.append((p[0] + u[0] * sign * w / 2,
                             p[1] + u[1] * sign * w / 2))
        a, b = ends
        if math.dist(a, b) > 0.05:
            out.append({"a": [round(a[0], 4), round(a[1], 4)],
                        "b": [round(b[0], 4), round(b[1], 4)],
                        "w": round(w, 3)})
    return out


# ---- openings: doors, windows, voids in the walls -----------------------------------
#: an opening: {"id", "name", "kind": "door" | "window" | "void",
#:   "wall": wall id, "pos": its centre along the wall's line (m from the
#:   wall's start), "w", "h", "sill" (from the level's floor),
#:   "swing": "left" | "right" (a door's hinge, seen from inside — a
#:   sliding door: the side it slides to), a door's "op": "swing" |
#:   "sliding" and "leaves": 1 | 2 (the library's types, 2026-10-08)}
OPENING_LABEL = {"door": "Door", "window": "Window", "void": "Opening"}
RAIL = 0.04             # m, a sliding door's rail (height and depth)
FRAME = 0.05            # m, a frame's face width
FRAME_DEPTH = 0.07      # m, a frame's depth through the wall
LEAF = 0.04             # m, a door leaf
FRAME_COLOR = (0.94, 0.94, 0.92, 1.0)
GLASS_COLOR = (0.62, 0.80, 0.90, 0.35)
LEAF_COLOR = (0.58, 0.42, 0.28, 1.0)
END_GAP = 0.05          # m kept between an opening and its wall's end
#                         (0.10 → 0.05 in 0.15.0: Marko, support #49 — a
#                          door 50 mm off a corner; the frame still fits)
HEAD_GAP = 0.0          # m kept between an opening's head and the wall's
#                         top (0.05 → 0 — Jhonatan #116, 23/11/2026: a
#                         window / door / Opening may go up to the ceiling)


def voids_with_free_grid(doc: dict) -> set:
    """The empty Openings a FREE grid stands in (on the hole's wall line,
    over half the hole's width) — the grid is what a click there means."""
    walls = {w["id"]: w for w in doc.get("walls") or []
             if w.get("kind", "line") == "line"}
    free = [e for e in doc.get("structure") or []
            if e.get("type") == "glazing" and e.get("place") == "free"
            and e.get("a") and e.get("b")]
    out = set()
    if not free:
        return out
    for o in doc.get("openings") or []:
        w = walls.get(o["wall"])
        if o.get("kind") != "void" or w is None:
            continue
        seg = W.centre(w)
        lo = float(o["pos"]) - float(o["w"]) / 2
        hi = float(o["pos"]) + float(o["w"]) / 2
        for e in free:
            if e.get("level") != w["level"]:
                continue
            (fa, da), (fb, db) = seg.project(e["a"]), seg.project(e["b"])
            if max(abs(da), abs(db)) > float(w["t"]) / 2 + 0.05:
                continue                     # beside the wall, not in it
            s0, s1 = sorted((fa * seg.L, fb * seg.L))
            if min(hi, s1) - max(lo, s0) > (hi - lo) / 2:
                out.add(o["id"])
                break
    return out


def end_gaps(wall: dict) -> tuple:
    """(g0, g1): how near its drawn ends (a, b) an opening of ``wall`` may
    come — END_GAP, or less where the face of a wall met there is nearer
    (``W.REACH``: a wall drawn on its inside face has its corners right on
    its drawn ends — Jhonatan #116, 2026-11-23). Never more than END_GAP:
    whatever fitted before still fits (an opening never vanishes)."""
    L = W.drawn(wall).L
    got = W.REACH.get(wall.get("id"))
    if not got:
        return END_GAP, END_GAP
    sa, sb = got
    return (min(END_GAP, max(float(sa), 0.0)),
            min(END_GAP, max(L - float(sb), 0.0)))


def opening_room(o: dict, wall: dict, others: list[dict],
                 wall_height: float) -> str | None:
    """Why an opening can't go there (None = it can): it must sit on a
    straight wall, wholly, clear of the wall's ends and of the wall's
    other openings, under the wall's top."""
    if wall.get("kind", "line") != "line":
        return "Openings go in straight walls (curved: not yet)"
    L = W.drawn(wall).L
    half = float(o["w"]) / 2
    if float(o["w"]) < 0.2 or float(o["h"]) < 0.2:
        return "Too small for an opening"
    # (a CORNER window — cornerwin.py: up to its wall's end at the corner)
    turn = o.get("corner") if o.get("kind") == "window" else None
    g0, g1 = end_gaps(wall)
    lo_gap = -1e-6 if turn == "a" else g0
    hi_gap = -1e-6 if turn == "b" else g1
    if o["pos"] - half < lo_gap - 1e-6 or \
            o["pos"] + half > L - hi_gap + 1e-6:
        return "It doesn't fit in that wall"
    # (1e-6: a 2.75 door in a 2.80 wall read 2.7499999… and was refused)
    # — a RAISED wall: from its raised floor (W.opening_lift; László #65)
    # — a wall with its own top: as high as it is THERE
    if W.top_of(wall) is not None:
        wall_height = W.top_low(wall, o["pos"] - half, o["pos"] + half)
    # — a wall with a SHAPE (F2): the room its shape leaves over the sill
    room = _shape_room(wall, o)
    if room is not None:
        if room <= 0.0:
            return "It doesn't fit in that wall"
        wall_height = float(o.get("sill", 0)) + W.opening_lift(wall) + room
    # (up to the wall's very top — a window or door to the ceiling, the
    # slab over it: Jhonatan #116, 23/11/2026; it stopped 5 cm under it)
    if float(o.get("sill", 0)) + float(o["h"]) > \
            wall_height - W.opening_lift(wall) - HEAD_GAP + 1e-6:
        return "Too tall for that wall"
    for p in others:
        if p.get("id") == o.get("id") or p["wall"] != o["wall"]:
            continue
        if abs(p["pos"] - o["pos"]) < (float(p["w"]) + float(o["w"])) / 2 \
                + 0.05:
            return "It runs into another opening of that wall"
    return None


#: an opening built SHORTER than it is kept this far under its wall's top
TALL_GAP = 0.05


def fitted(o: dict, wall: dict, others: list[dict],
           wall_height: float) -> dict | None:
    """The opening as it is BUILT in its wall: as it is — or, too tall for
    the wall now (its level made lower), cut down to fit, 5 cm under the
    top (its record keeps its height: the level back up, it is whole
    again). It used to vanish, the wall left plain, and still took its
    place: a door clicked there was refused (his test, 2026-10-15: Level 1
    from 4.00 to 3.00 m, its 2.75 m shop door gone). None: it can't be
    built there at all."""
    why = opening_room(o, wall, others, wall_height)
    if why is None:
        return o
    if why != "Too tall for that wall":
        return None
    sill = float(o.get("sill", 0.0)) + W.opening_lift(wall)
    if W.top_of(wall) is not None:      # its own top: as high as it is there
        half = float(o["w"]) / 2
        wall_height = W.top_low(wall, o["pos"] - half, o["pos"] + half)
    room = _shape_room(wall, o)         # its shape: what is left over it
    if room is not None:
        if room <= 0.0:
            return None
        wall_height = sill + room
    h = math.floor((wall_height - TALL_GAP - sill) * 1000 + 1e-6) / 1000
    if h < 0.2:
        return None                    # its sill over the wall's top
    o2 = dict(o, h=h)
    return o2 if opening_room(o2, wall, others, wall_height) is None \
        else None


# ---- a wall with a SHAPE (PLANO_CURVAS_E_FORMAS F2, 2026-11-13) ----------------
def shape_now(wall: dict):
    """The wall's shape fitted to its length now (wallshape.stretched) —
    None: a plain wall, or a shape that no longer fits (then it is built
    as a rectangle at its height, the shape kept in the record)."""
    from . import wallshape as WS
    prof = WS.profile_of(wall)
    if prof is None:
        return None
    return WS.stretched(prof, W.drawn(wall).L)


def _shape_room(wall: dict, o: dict) -> float | None:
    """How tall a box the wall's shape leaves over the opening's sill, its
    width and END_GAP each side — None: the wall has no shape."""
    prof = shape_now(wall)
    if prof is None:
        return None
    from . import profilecut as PC
    from . import wallshape as WS
    L = W.drawn(wall).L
    half = float(o["w"]) / 2
    # in the shape's own heights (from the wall's foot)
    zs = float(o.get("sill", 0.0)) + W.opening_lift(wall) \
        - float(wall.get("base", 0.0))
    out, _arcs = WS.outline(prof, 0.0)
    return PC.room_above(out, (0.0, L), float(o["pos"]) - half - END_GAP,
                         float(o["pos"]) + half + END_GAP, max(zs, 0.0))


def opening_loops(ops: list[dict], z0: float, b: float, top: float,
                  dropped: bool = False) -> list:
    """The openings as the holes they cut in the wall's front, (s, z)
    loops — the same holes ``wall_with_openings`` cuts (a door 0.1 mm
    through the foot, an arched door's arch, a shape's outline)."""
    from shapely.geometry import Polygon, box
    from shapely.geometry.polygon import orient
    from . import shapes as SH
    eps = 1e-4
    out = []
    for o in ops:
        s0 = float(o["pos"]) - float(o["w"]) / 2
        s1 = float(o["pos"]) + float(o["w"]) / 2
        loop = SH.outline(o, z0)
        if loop is not None:
            g = Polygon(loop).buffer(0)
            foot = [s for s, z in loop if z <= b + eps]
            if len(foot) >= 2:
                g = g.union(box(min(foot), b - eps, max(foot), b))
        else:
            zs = max(b, z0 + float(o.get("sill", 0.0)))
            if dropped and float(o.get("sill", 0.0)) <= 0:
                # (a sunken floor's: from there, W.SUNK)
                zs = max(b, z0 + float(o.get("sill", 0.0)) - 0.01)
                if dropped == CORE:      # (on a layered slab's core: #122)
                    zs = b
            zt = min(top, z0 + float(o.get("sill", 0.0)) + float(o["h"]))
            arc = door_arch(o, z0, top)
            if arc is not None:
                zt = arc[0] + arc[1]
            if zt - zs <= 0.01:
                continue
            zlo = zs - (eps if zs <= b + eps else 0)
            if arc is not None:
                g = Polygon([(s0, zlo), (s1, zlo)]
                            + arch_points(*arc)).buffer(0)
            else:
                g = box(s0, zlo, s1, zt + (eps if zt >= top - eps else 0))
        if g.is_empty or g.geom_type != "Polygon":
            continue
        out.append([(x, z) for x, z in
                    list(orient(g, 1.0).exterior.coords)[:-1]])
    return out


def _shape_faces(piece: dict, seg, shape: tuple, split_c=None,
                 joint_c=None, wrap: bool = False) -> list:
    """One plan piece of a shaped wall as its closed solid
    (profilecut.wall_faces) — the marks the rest reads kept (``reveal``,
    ``joint``, ``curve``: an arc's strips drawn smooth). ``wrap``: its
    cut's edges marked too (``"wrap"`` — layered_faces dresses them)."""
    from . import profilecut as PC
    outline, span, holes, arcs = shape
    got = PC.wall_faces(piece["outer"], seg.p0, seg.u, outline, span, holes,
                        arcs, split_c=split_c, joint_c=joint_c)
    # («curve» k: the arc's index — 0 too; compat reads it as a flag)
    zs = [z for _s, z in outline]
    return [dict({k: v for k, v in f.items() if k not in ("part", "hole")},
                 **({"curve": True} if "curve" in f else {}),
                 **({"wrap": True} if wrap and f["part"] == "edge"
                    and not _lid(f, min(zs), max(zs)) else {}))
            for f in got]


def _lid(f: dict, lo: float, hi: float) -> bool:
    """A level face at a shape's foot or at its full height (not a step of
    its curve): the wall's foot, the top under its slab."""
    if "curve" in f:
        return False
    zs = [p[2] for p in f["loop"]]
    return max(zs) - min(zs) < 1e-6 and (abs(zs[0] - lo) < 1e-5
                                         or abs(zs[0] - hi) < 1e-5)


def _profile_parts(w: dict, prof: dict, pieces, openings: list, z0: float,
                  drop: float, runs=(), extra=(), wrap: bool = True):
    """wall_parts for a wall with a shape: its shape from clear end to
    clear end, each end's slice carried on over its corner (no step);
    its openings cut out; its layers as ever. No corner caps (the corner
    keeps its mitre) and no top cut (the shape is its top). ``wrap``: the
    shape is the user's — the finish goes round its cut (layered_faces)."""
    from . import wallshape as WS
    seg = W.centre(w)
    span = W.clear_span(w, pieces)
    zf = z0 + float(w.get("base", 0.0))
    b = zf - drop
    top = zf + WS.peak(prof)
    if top - b < 0.01:
        return None
    ops = [W.lifted(f, w) for f in (fitted(o, w, openings, top - z0)
                                    for o in openings
                                    if o["wall"] == w["id"]) if f is not None]
    ops += ramp_voids(w, pieces, runs, z0, b, top)
    # its PATTERN (P3 D2, 30/11/2026): pierced under its shape, as a plain
    # wall's (wall_parts) — not with a corner window (its hole runs on
    # through the wall's end: the wall as before)
    PW, prs = (None if extra else _pattern_of(w)), []
    if PW is not None:
        try:
            prs = PW.rects(w, pieces, ops, z0, b, top)
        except Exception:  # noqa: BLE001 — a bad pattern: the plain wall
            PW, prs = None, []
        ops += PW.voids(w, prs, z0) if prs else []
    outline, arcs = WS.outline(prof, zf, b)
    # (``extra``: a corner window's holes — on through the wall's end)
    shape = (outline, span, opening_loops(ops, z0, b, top, _dropped(w, drop))
             + _corner_loops(extra, z0, b, top), arcs)
    if len(W.layers_of(w)) > 1:
        faces = layered_faces(w, pieces, seg, ops, z0, b, top, _dropped(w, drop),
                              shape=shape, wrap=wrap)
    else:
        faces = [f for pc in pieces for f in _shape_faces(pc, seg, shape)]
    hid = LV.indexes(W.layers_of(w), w.get("_hide"))
    if hid and len(W.layers_of(w)) > 1:
        faces = [f for f in faces if layer_of_color(
            f.get("color") if isinstance(f, dict) else None) not in hid]
    panel = []
    if PW is not None:                  # (its own piece: pattern_piece)
        try:
            faces = PW.drop_seams(faces, w, prs)
            panel = PW.panel_faces(w, pieces, prs, z0, b, top)
        except Exception:  # noqa: BLE001 — its voids stay open
            panel = []
    made = []
    for o in ops:
        parts = opening_parts(o, seg, z0, w, top)
        if parts:
            made.append((o, parts))
    if panel:
        made.append((pattern_piece(w), panel))
    return faces, made


def _corner_loops(extra, z0: float, b: float, top: float) -> list:
    """A corner window's holes (cornerwin.resolve: (s0, s1, z_lo, z_hi),
    heights from the level's floor) as (s, z) loops — up to the wall's top
    (HEAD_GAP, as ``opening_room``: 5 cm kept until 23/11/2026, #116)."""
    out = []
    for s0, s1, zl, zh in extra or ():
        lo = max(b, z0 + zl)
        hi = min(z0 + zh, top - HEAD_GAP)
        if hi - lo <= 0.01:
            continue
        lo -= 1e-4 if lo <= b + 1e-4 else 0.0
        hi += 1e-4 if hi >= top - 1e-4 else 0.0    # through the top
        out.append([(s0, lo), (s1, lo), (s1, hi), (s0, hi)])
    return out


def _corner_rect(w: dict, pieces, z0: float, under: float):
    """The shape a wall with a corner window is built from: its own (the
    Shape tab's), its top's (sloped, a gable — ``wallshape.from_top``) or
    its plain rectangle — None: it can't be (its foot over its top)."""
    from . import wallshape as WS
    prof = shape_now(w) if w.get("profile") else None
    if prof is not None:
        return prof
    if W.top_of(w) is not None:
        return WS.from_top(w, W.clear_span(w, pieces))
    base = float(w.get("base", 0.0) or 0.0)
    top = under if w.get("height", "level") == "level" \
        else z0 + float(w["height"])
    H = top - z0 - base
    L = W.drawn(w).L
    if H < 0.05 or L < 0.05:
        return None
    return {"ctrl": [[0.0, 0.0], [L, 0.0], [L, H], [0.0, H]],
            "curves": {"r": {}, "arc": {}}, "L": round(L, 4),
            "was": w.get("height", "level")}


def _clip(poly, p0, u, s, keep_more: bool) -> list:
    """The part of a plan polygon on one side of the line across the
    wall's axis at distance s (Sutherland–Hodgman, one half-plane)."""
    def d(p):
        return ((p[0] - p0[0]) * u[0] + (p[1] - p0[1]) * u[1] - s) * \
            (1 if keep_more else -1)
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        da, db = d(a), d(b)
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out if len(out) >= 3 and abs(_area(out)) > 1e-9 else []


#: an arch's curve, in steps (half a circle)
ARCH_STEPS = 24


def door_arch(o: dict, z0: float, top: float | None = None):
    """An ARCHED door's arch (0.15.0, B6): (where it springs — z, its
    radius, its centre along the wall) — None for any other opening. A
    round arch over the door's width; the leaf at least 60 cm tall under
    it; never through the wall's top."""
    if o.get("kind") != "door" or o.get("top") != "arched" \
            or o.get("op", "swing") != "swing":
        return None
    zs = z0 + float(o.get("sill", 0.0))
    zt = zs + float(o["h"])
    r = float(o["w"]) / 2
    spring = max(zs + 0.60, zt - r)
    if top is not None:
        spring = min(spring, top - r - 0.01)
    return spring, r, float(o["pos"])


def arch_points(spring: float, r: float, sc: float) -> list:
    """The arch's curve, (s, z), from its right springing over to its
    left (angle 0 → π)."""
    return [(sc + r * math.cos(math.pi * k / ARCH_STEPS),
             spring + r * math.sin(math.pi * k / ARCH_STEPS))
            for k in range(ARCH_STEPS + 1)]


def _sz_prism(p0, u, n, pts, c0, c1, color) -> list:
    """A solid drawn in a wall's plane — ``pts`` (s, z) one loop — and
    across it c0..c1: its two faces and its sides, turned outward."""
    def P(s, c, z):
        return (p0[0] + u[0] * s + n[0] * c, p0[1] + u[1] * s + n[1] * c, z)
    k = len(pts)
    mid = (sum(s for s, _z in pts) / k, (c0 + c1) / 2,
           sum(z for _s, z in pts) / k)
    mid3 = P(*mid)
    out = []

    def add(loop):
        a, b, d = loop[0], loop[1], loop[2]
        e1 = [b[i] - a[i] for i in range(3)]
        e2 = [d[i] - a[i] for i in range(3)]
        nrm = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2],
               e1[0] * e2[1] - e1[1] * e2[0])
        fc = [sum(p[i] for p in loop) / len(loop) - mid3[i] for i in range(3)]
        if sum(nrm[i] * fc[i] for i in range(3)) < 0:
            loop = list(reversed(loop))
        out.append({"loop": loop, "holes": [], "color": color})
    add([P(s, c0, z) for s, z in pts])
    add([P(s, c1, z) for s, z in pts])
    for i in range(k):
        (sa, za), (sb, zb) = pts[i], pts[(i + 1) % k]
        add([P(sa, c0, za), P(sb, c0, zb), P(sb, c1, zb), P(sa, c1, za)])
    return out


def wall_with_openings(piece: dict, seg, ops: list[dict], z0: float,
                       b: float, top: float, dropped: bool = False,
                       split_c: float | None = None,
                       joint_c: float | None = None) -> list:
    """A straight wall's solid with its openings, made as a plan draws
    it: each long face is ONE face with the openings cut out of it (a
    window: a hole; a door: a notch from the floor) — no seams running
    floor to ceiling past the jambs; then the openings' own faces (jambs,
    head, sill); the top and bottom faces lose what the openings take.
    ``split_c`` (a wall's LAYER, 2026-11-01): the openings' own faces cut
    at that offset across the wall (the frame's plane) and marked
    ``"reveal": −1 | +1`` — the side of it they lie on (layered_faces
    gives each the finish of its side). ``joint_c``: the offset of the
    face it shares with the layer outside it — its openings cut 1 mm wider
    (JOINT_GAP): seen edge-on at the reveal it drew a line of its colour
    through the finish (his test, 2026-11-01)."""
    from shapely.geometry import Point, Polygon, box
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    p0, u = seg.p0, seg.u
    poly = _ccw(list(piece["outer"]))
    eps = 1e-4
    spans = []                       # (s0, s1, zs, zt) — clipped to the wall
    arches = {}                      # span index → (spring, r, sc): ARCHED
    shaped = {}                      # span index → its outline (shapes.py)
    from . import shapes as SH
    for o in ops:
        loop = SH.outline(o, z0)
        if loop is not None:         # a SHAPE (2026-10-31): its outline
            zs = min(z for _s, z in loop)
            zt = max(z for _s, z in loop)
            if SH.shape_of(o) in ("circle", "oval"):
                zs += 3 * eps        # (on the floor only at a point: the
                #                      wall's foot stays whole under it)
            if zt - zs > 0.01:
                shaped[len(spans)] = loop
                spans.append((o["pos"] - o["w"] / 2, o["pos"] + o["w"] / 2,
                              zs, zt))
            continue
        zs = max(b, z0 + float(o.get("sill", 0.0)))
        # a wall gone down through its slab: a door's sill face 1 cm under
        # the floor — on it, it would share the slab's top; down to the
        # wall's foot, a 20 cm pit showed under every door
        # (on a sunken floor its sill is under the level's: from there —
        # Drazen #105, W.SUNK)
        if dropped and float(o.get("sill", 0.0)) <= 0:
            zs = max(b, z0 + float(o.get("sill", 0.0)) - 0.01)
            if dropped == CORE:
                # a wall on a layered slab's CORE (Irwan #122, 28/11/2026):
                # down to its foot — the floor's finishes run on under the
                # door (``doorways``), never the wall's 1 cm strip there
                zs = b
        zt = min(top, z0 + float(o.get("sill", 0.0)) + float(o["h"]))
        arc = door_arch(o, z0, top)
        if arc is not None:
            zt = arc[0] + arc[1]                 # its crown
        if zt - zs > 0.01:
            if arc is not None:
                arches[len(spans)] = arc
            spans.append((o["pos"] - o["w"] / 2, o["pos"] + o["w"] / 2,
                          zs, zt))

    def S(p):
        return (p[0] - p0[0]) * u[0] + (p[1] - p0[1]) * u[1]

    faces = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        L = math.dist(p, q)
        if L < 1e-9:
            continue
        d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        along = abs(d[0] * u[1] - d[1] * u[0]) < 1e-6
        if not along:                # an end (square, mitred): whole
            faces.append([(p[0], p[1], b), (q[0], q[1], b),
                          (q[0], q[1], top), (p[0], p[1], top)])
            continue
        # this long face in its own (t along p→q, z) plane
        sp, sign = S(p), 1.0 if (d[0] * u[0] + d[1] * u[1]) > 0 else -1.0
        cut = []
        joint = False
        for k, (s0, s1, zs, zt) in enumerate(spans):
            t0, t1 = sorted(((s0 - sp) * sign, (s1 - sp) * sign))
            if t1 > eps and t0 < L - eps:
                zlo = zs - (eps if zs <= b + eps else 0)
                if k in shaped:                  # its outline, as it is
                    pts = [((s - sp) * sign, z) for s, z in shaped[k]]
                    hole = Polygon(pts).buffer(0)
                    foot = [t for t, z in pts if z <= b + eps]
                    if len(foot) >= 2:          # on the foot: through it
                        hole = hole.union(box(min(foot), b - eps, max(foot),
                                              b))
                    cut.append(hole)
                    continue
                if k in arches:                # up to its spring, the arch
                    spring, r, sc = arches[k]
                    pts = [(s0, zlo), (s1, zlo)] + arch_points(spring, r, sc)
                    cut.append(Polygon([((s - sp) * sign, z)
                                        for s, z in pts]).buffer(0))
                    continue
                cut.append(box(t0, zlo,
                               t1, zt + (eps if zt >= top - eps else 0)))
        region = box(0, b, L, top)
        if cut:
            hole = unary_union(cut)
            if joint_c is not None and abs(
                    (p[0] - p0[0]) * -u[1] + (p[1] - p0[1]) * u[0]
                    - joint_c) < 1e-6:
                hole = hole.buffer(JOINT_GAP, join_style=2)
                joint = True
            region = region.difference(hole)
        for g in getattr(region, "geoms", [region]):
            if g.is_empty or g.area < 1e-8:
                continue
            g = orient(g, 1.0)

            def P3(tz):
                t, z = tz
                return (p[0] + d[0] * t, p[1] + d[1] * t, z)
            face = {"loop": [P3(c) for c in list(g.exterior.coords)[:-1]],
                    "holes": [[P3(c) for c in list(r.coords)[:-1]]
                              for r in g.interiors]}
            if joint:
                # its edges round the openings (on the cut's outline):
                # hidden — seams.reveal_edges
                rim = hole.boundary
                face["joint"] = [
                    (P3(a), P3(q)) for ring in [g.exterior] + list(
                        g.interiors)
                    for a, q in zip(list(ring.coords), list(ring.coords)[1:])
                    if rim.distance(Point((a[0] + q[0]) / 2,
                                          (a[1] + q[1]) / 2)) < 1e-6]
            faces.append(face)
    # the openings' own faces: jambs, head, sill (across the wall)
    nrm = (-u[1], u[0])
    for k, (s0, s1, zs, zt) in enumerate(spans):
        # where the two long faces are at s (the faces' across offsets)
        offs = sorted({round((pt[0] - p0[0]) * nrm[0]
                             + (pt[1] - p0[1]) * nrm[1], 6) for pt in poly})
        c_lo, c_hi = offs[0], offs[-1]

        def P(s, c, z):
            return (p0[0] + u[0] * s + nrm[0] * c,
                    p0[1] + u[1] * s + nrm[1] * c, z)

        def strip(make):
            """One of its faces across the wall — ``make(lo, hi)``: its
            loop from offset lo to hi — whole, or cut at ``split_c``."""
            if split_c is None:
                faces.append(make(c_lo, c_hi))
                return
            cuts = [(c_lo, c_hi)]
            if c_lo + eps < split_c < c_hi - eps:
                cuts = [(c_lo, split_c), (split_c, c_hi)]
            for lo, hi in cuts:
                faces.append({"loop": make(lo, hi), "holes": [],
                              "reveal": -1 if (lo + hi) / 2 < split_c
                              else 1})
        if k in shaped:
            # a SHAPE: a strip through the wall on each side of its outline
            # (counter-clockwise: each faces into the hole) — none on the
            # wall's foot
            loop = shaped[k]
            for i in range(len(loop)):
                (sa, za), (sb, zb) = loop[i], loop[(i + 1) % len(loop)]
                if za <= b + eps and zb <= b + eps:
                    continue
                strip(lambda lo, hi: [P(sb, lo, zb), P(sb, hi, zb),
                                      P(sa, hi, za), P(sa, lo, za)])
            continue
        if k in arches:
            # an ARCH: jambs up to its spring, then its soffit — strips
            # left to right over the curve, each turned like the head
            spring, r, sc = arches[k]
            strip(lambda lo, hi: [P(s0, lo, zs), P(s0, hi, zs),
                                  P(s0, hi, spring), P(s0, lo, spring)])
            strip(lambda lo, hi: [P(s1, lo, zs), P(s1, lo, spring),
                                  P(s1, hi, spring), P(s1, hi, zs)])
            arc = arch_points(spring, r, sc)[::-1]
            for (sa, za), (sb, zb) in zip(arc, arc[1:]):
                strip(lambda lo, hi: [P(sa, lo, za), P(sa, hi, za),
                                      P(sb, hi, zb), P(sb, lo, zb)])
            if zs > b + eps:
                strip(lambda lo, hi: [P(s0, lo, zs), P(s1, lo, zs),
                                      P(s1, hi, zs), P(s0, hi, zs)])
            continue
        # jambs: at s0 facing +u, at s1 facing −u (into the opening);
        # (u, n, z) is right-handed: n × z = u
        strip(lambda lo, hi: [P(s0, lo, zs), P(s0, hi, zs), P(s0, hi, zt),
                              P(s0, lo, zt)])
        strip(lambda lo, hi: [P(s1, lo, zs), P(s1, lo, zt), P(s1, hi, zt),
                              P(s1, hi, zs)])
        if zt < top - eps:                       # the head, facing down
            strip(lambda lo, hi: [P(s0, lo, zt), P(s0, hi, zt),
                                  P(s1, hi, zt), P(s1, lo, zt)])
        if zs > b + eps:                         # the sill, facing up
            strip(lambda lo, hi: [P(s0, lo, zs), P(s1, lo, zs),
                                  P(s1, hi, zs), P(s0, hi, zs)])
    # top and bottom: the plan, less what reaches them
    for z, up in ((top, True), (b, False)):
        plan = Polygon(poly)
        bands = [box(min(s0, s1), -1e3, max(s0, s1), 1e3)
                 for s0, s1, zs, zt in spans
                 if (zt >= top - eps if up else zs <= b + eps)]
        if bands:
            from shapely import affinity
            ang = math.degrees(math.atan2(u[1], u[0]))
            band = affinity.rotate(unary_union(bands), ang, origin=(0, 0))
            band = affinity.translate(band, p0[0], p0[1])
            plan = plan.difference(band)
        for g in getattr(plan, "geoms", [plan]):
            if g.is_empty or g.area < 1e-8:
                continue
            g = orient(g, 1.0)
            loop = [(c[0], c[1], z) for c in list(g.exterior.coords)[:-1]]
            holes = [[(c[0], c[1], z) for c in list(r.coords)[:-1]]
                     for r in g.interiors]
            if not up:                           # the bottom faces down
                loop = list(reversed(loop))
                holes = [list(reversed(h)) for h in holes]
            faces.append({"loop": loop, "holes": holes})
    return faces


#: m — a layer joint's openings cut this much wider (wall_with_openings)
JOINT_GAP = 0.001


def _box(p0, u, n, sa, sb, ca, cb, za, zb, color) -> list:
    """A box along a wall: axial sa..sb, across ca..cb (n side), height
    za..zb — six faces, outward, each with its colour."""
    def P(s, c, z):
        return (p0[0] + u[0] * s + n[0] * c, p0[1] + u[1] * s + n[1] * c, z)
    c = [P(sa, ca, za), P(sb, ca, za), P(sb, cb, za), P(sa, cb, za),
         P(sa, ca, zb), P(sb, ca, zb), P(sb, cb, zb), P(sa, cb, zb)]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
             (2, 3, 7, 6), (3, 0, 4, 7)]
    # (u, n, z) is right-handed: these loops face outward
    return [{"loop": [c[i] for i in q], "holes": [], "color": color}
            for q in quads]


def door_side(o: dict, wall: dict | None) -> float:
    """The side a door opens to (its leaf, its rail): +1 / −1 across its
    wall — the wall's inside, turned for a door that opens OUT (``out``:
    read from a CAD's swing, 2026-10-09 — a wall holds doors opening
    both ways)."""
    inside = 1.0 if wall is None or float(wall.get("side", 1)) >= 0 \
        else -1.0
    return -inside if o.get("out") else inside


def door_opens_sides(o: dict) -> bool:
    """A door whose «Opens» (In / Out) shows: a swing door, and a sliding
    one of ONE leaf — a barn's, a glass one's moving pane (support #113,
    19/11/2026). Two sliding leaves run inside the wall: no side; a
    garage door and a shopfront have their own."""
    op = o.get("op", "swing")
    return op == "swing" or (op == "sliding"
                             and int(o.get("leaves", 1) or 1) == 1
                             and not door_pocket(o))


#: a POCKET door's leaf (support #114, 22/11/2026): 3 cm into its pocket
#: when shut, 1 cm still out wide open — no face shared with the jamb
POCKET_IN, POCKET_OUT = 0.03, 0.01


def door_pocket(o: dict) -> bool:
    """A POCKET door (Scrigno — support #114, 22/11/2026): ONE leaf that
    runs into the wall, in its middle. (Two sliding leaves always did.)"""
    return (o.get("op") == "sliding" and o.get("pocket") is True
            and o.get("leaf") != "glass" and door_leaves(o) == 1)


def pocket_run(o: dict, wall, a: float, b: float) -> float:
    """How far a pocket door's leaf runs into its wall, wide open — its
    clear opening, as far as the wall lets it (10 cm short of its end)."""
    back, on = _room(wall, a, b)
    room = back if o.get("swing", "left") == "left" else on
    return max(min(b - a - 0.002 - POCKET_OUT, room - POCKET_IN), 0.0)


def pocket_leaf(o: dict, wall, a: float, b: float, opn: float) -> tuple:
    """A pocket door's leaf along its wall, ``opn`` (0…1) open: (s0, s1)."""
    left = o.get("swing", "left") == "left"
    s = opn * pocket_run(o, wall, a, b) * (-1.0 if left else 1.0)
    return ((a - POCKET_IN + s, b - 0.002 + s) if left
            else (a + 0.002 + s, b + POCKET_IN + s))


def pocket_half(wall) -> float:
    """Half a pocket door leaf's thickness: the leaf's, in a wall thick
    enough — a thin one keeps 1 cm of it each side."""
    t = float(wall["t"]) if wall else 1.0
    return max(min(LEAF, t - 0.02), 0.01) / 2


#: a GLAZED sliding door's leaves (his ask, 21/11/2026: «não há uma porta
#: com mais de dois painéis?»): 1 = one sliding over a fixed pane, 2 = two
#: parting in the middle, 3 / 4 / 6 panes in two tracks, as the sliding
#: window's
GLASS_DOOR_LEAVES = (1, 2, 3, 4, 6)
#: 3+ panes: each one's track (B back, F front) and which slide, which way
#: (−1 left, +1 right) — the middle ones open; never two in one track over
#: each other (coplanar faces flicker)
DOOR_PANE_TRACKS = {3: "FBF", 4: "BFBF", 6: "BFBFBF"}
DOOR_PANE_MOVES = {3: {0: 1}, 4: {1: -1, 2: 1}, 6: {2: -1, 3: 1}}
PANE_LAP = 0.05          # m, two panes over each other when shut


def door_leaves(o: dict) -> int:
    """How many leaves a door has: a glazed sliding one 1, 2, 3, 4 or 6
    (``GLASS_DOOR_LEAVES``), any other 1 or 2 — whatever the record says."""
    try:
        k = int(o.get("leaves", 1) or 1)
    except (TypeError, ValueError):
        k = 1
    if o.get("op") == "sliding" and o.get("leaf") == "glass":
        if k in GLASS_DOOR_LEAVES:
            return k
        return 4 if k == 5 else 6 if k > 6 else 1
    return 2 if k == 2 else 1


def door_panes(o: dict, a: float, b: float, opn: float = 0.0) -> list:
    """A glazed sliding door of 3+ panes within ``a``..``b``: [(s0, s1,
    track, move)] — equal panes 5 cm over each other, the moving ones
    ``opn`` (0…1) of their run: over their neighbour (4 panes), or up to
    just short of the next pane of their own track (3, 6)."""
    k = door_leaves(o)
    tracks, moves = DOOR_PANE_TRACKS[k], DOOR_PANE_MOVES[k]
    lw = (b - a + (k - 1) * PANE_LAP) / k
    run = lw - PANE_LAP if k == 4 else lw - 2 * PANE_LAP - 0.005
    out = []
    for i in range(k):
        s0 = a + i * (lw - PANE_LAP)
        mv = moves.get(i, 0)
        s = mv * opn * run
        out.append((s0 + s, s0 + lw + s, tracks[i], mv))
    return out


class _Frame:
    """Boxes along a wall (``_box`` in its frame) — and, turned about a
    hinge, in a leaf's own frame (the shopfront's doors)."""

    def __init__(self, p0, u, n) -> None:
        self.p0, self.u, self.n = p0, u, n

    def __call__(self, sa, sb, ca, cb, za, zb, color) -> list:
        return _box(self.p0, self.u, self.n, sa, sb, ca, cb, za, zb, color)

    def turned(self, hinge, back: bool, side: float, th: float):
        p0, u, n = self.p0, self.u, self.n
        h = (p0[0] + u[0] * hinge, p0[1] + u[1] * hinge)
        base = (-u[0], -u[1]) if back else u
        d = (math.cos(th) * base[0] + math.sin(th) * side * n[0],
             math.cos(th) * base[1] + math.sin(th) * side * n[1])
        return _Frame(h, d, (-d[1], d[0]))


def opening_parts(o: dict, seg, z0: float, wall: dict | None = None,
                  top: float | None = None) -> list:
    """The frame (and glass / leaves) of an opening — ``_opening_parts`` —
    its glass made OPAQUE when ``o["glass"] == "opaque"`` (his ask,
    2026-10-14: IngeTrazo has no reflections, and it draws the lines
    behind any see-through glass; an opaque pane reads as glass at a
    distance and hides them). Every see-through face of it: alpha 1."""
    faces = _opening_parts(o, seg, z0, wall, top)
    try:                                    # its trim and sill (trim.py)
        from . import trim as TR
        # (an arch: its trim follows the arch — trim._arch_trim)
        faces = faces + TR.parts(o, seg, z0, wall, top)
    except Exception:  # noqa: BLE001 — the opening without them
        # …written down (audit 20/11/2026, #11: its trim gone, no trace)
        from . import compat as _C
        _C.log_error(f"trim of «{o.get('name', '?')}»")
    from .openfinish import GLASS_TINTS
    tint = GLASS_TINTS.get(o.get("glass"))
    if tint is not None:
        # a TINTED glass (#31 A3): grey / bronze / green, see-through
        return [dict(f, color=tint) if isinstance(f, dict)
                and f.get("color") is not None and len(f["color"]) > 3
                and f["color"][3] < 1.0 else f for f in faces]
    if o.get("glass") != "opaque":
        return faces
    glass = [i for i, f in enumerate(faces) if isinstance(f, dict)
             and f.get("color") is not None and len(f["color"]) > 3
             and f["color"][3] < 1.0]
    # an opaque pane 3× as thick (24 mm, a double glazing): 8 mm let its
    # BACK show through from afar — yellow streaks moving with the camera,
    # the depth buffer's grain (his screen, 2026-10-16). A see-through one
    # never shows it (drawn without depth).
    thick = _thicker(faces, glass, seg, OPAQUE_GLASS_K)
    out = []
    for i, f in enumerate(thick):
        if i in glass:
            c = f["color"]
            f = dict(f, color=tuple(c[:3]) + (1.0,))
        out.append(f)
    return out


#: an opaque pane this many times its own thickness (see opening_parts)
OPAQUE_GLASS_K = 3.0


def _thicker(faces, idx, seg, k: float) -> list:
    """The faces ``idx`` (thin boxes across the wall: panes) made ``k``
    times as thick about their own middle — each pane's two faces found
    from its side faces' span across the wall (≤ 3 cm)."""
    n = (-seg.u[1], seg.u[0])
    p0 = seg.p0

    def c_of(q):
        return (q[0] - p0[0]) * n[0] + (q[1] - p0[1]) * n[1]
    pairs = set()
    for i in idx:
        cs = [c_of(q) for q in faces[i]["loop"]]
        lo, hi = min(cs), max(cs)
        if 1e-5 < hi - lo <= 0.03:
            pairs.add((round(lo, 6), round(hi, 6)))
    if not pairs:
        return faces

    def moved(q):
        c = c_of(q)
        for lo, hi in pairs:
            if abs(c - lo) < 1e-5 or abs(c - hi) < 1e-5:
                m = (lo + hi) / 2
                d = (c - m) * (k - 1.0)
                return (q[0] + n[0] * d, q[1] + n[1] * d, q[2])
        return q
    out = list(faces)
    for i in idx:
        f = faces[i]
        out[i] = dict(f, loop=[moved(q) for q in f["loop"]],
                      holes=[[moved(q) for q in h] for h in
                             f.get("holes") or []])
    return out


#: m — a door's lining stops this far inside each wall face (the trim's
#: back is 1 mm into the wall: never a face shared with it)
LINING_IN = 0.002


def door_lined(o: dict, wall: dict | None) -> bool:
    """A door whose frame lines the WHOLE wall thickness: one with a trim,
    in a plain wall (not a curtain wall, not a shopfront, not arched)."""
    if o.get("kind") != "door" or wall is None or wall.get("cw") \
            or o.get("op") == "shop" or o.get("top") == "arched":
        return False
    from . import trim as TR
    return TR.keys_of(o, "door").get("trim", "none") != "none"


def _opening_parts(o: dict, seg, z0: float, wall: dict | None = None,
                   top: float | None = None) -> list:
    """The frame (and glass / leaves) of an opening, on the wall's centre
    line: faces with their colours. A void has none. A door: one or two
    leaves, hinged («swing») or SLIDING — one leaf runs on a rail on the
    wall's inside face, two part in the middle within the frame."""
    if o["kind"] == "void":
        return _void_pattern(o, seg, z0, wall)
    p0, u = seg.p0, seg.u
    n = (-u[1], u[0])
    s0, s1 = o["pos"] - o["w"] / 2, o["pos"] + o["w"] / 2
    zs = z0 + float(o.get("sill", 0.0))
    zt = zs + float(o["h"])
    if o.get("op") == "shop":       # a shopfront / shop window (shopfront.py)
        from . import shopfront
        return [face for p in shopfront.parts(o, _Frame(p0, u, n), s0, s1,
                                              zs, zt, wall, top)
                for face in p]
    hd = FRAME_DEPTH / 2
    f = FRAME
    from .openfinish import frame_rgb
    fc = frame_rgb(o, FRAME_COLOR)          # its colour chip (2026-10-27)
    arc = door_arch(o, z0, top)
    if arc is not None:
        # an ARCHED door: jambs and a transom at the spring, the leaf under
        # it; over it a frame round the arch and a half-round glass light
        spring, r, sc = arc
        parts = [_box(p0, u, n, s0, s0 + f, -hd, hd, zs, spring, fc),
                 _box(p0, u, n, s1 - f, s1, -hd, hd, zs, spring, fc),
                 _box(p0, u, n, s0 + f, s1 - f, -hd, hd, spring - f, spring,
                      fc)]
        outer = arch_points(spring, r, sc)
        inner = arch_points(spring, r - f, sc)
        for k in range(ARCH_STEPS):
            parts.append(_sz_prism(p0, u, n, [outer[k], outer[k + 1],
                                              inner[k + 1], inner[k]],
                                   -hd, hd, fc))
        parts.append(_sz_prism(p0, u, n, inner, -0.004, 0.004, GLASS_COLOR))
        parts += _door_leaves(o, p0, u, n, s0 + f, s1 - f, zs + 0.01,
                              spring - f, spring, wall)
        return [face for p in parts for face in p]
    from . import shapes as SH
    loop = SH.outline(o, z0)
    if loop is not None:                # a window with a SHAPE (2026-10-31)
        return _shaped_parts(o, loop, p0, u, n, z0, wall, fc)
    if o["kind"] == "door" and door_lined(o, wall):
        # a door with its TRIM: the frame (the jamb lining) through the
        # wall's whole thickness — no bare wall between it and the trim, as
        # on site (his ask, 2026-10-22: «cover the cement at least»); 2 mm
        # in from each face: the trim's back (1 mm in) never shares it
        hd = float(wall["t"]) / 2 - LINING_IN
    # a CORNER window's part (cornerwin.py): no jamb on its corner's end —
    # the post, or the other part, is there («_pane_end»: its pane's end
    # there, glass to glass). Any other opening: both jambs, as ever.
    oe = o.get("_open_end")
    fa = 0.0 if oe == "lo" else f
    fb = 0.0 if oe == "hi" else f
    parts = [_box(p0, u, n, s0 + f, s1 - f, -hd, hd, zt - f, zt, fc)
             if oe is None else
             _box(p0, u, n, s0 + fa, s1 - fb, -hd, hd, zt - f, zt, fc)]
    if oe != "lo":
        parts.insert(0, _box(p0, u, n, s0, s0 + f, -hd, hd, zs, zt, fc))
    if oe != "hi":
        parts.insert(1 if oe != "lo" else 0,
                     _box(p0, u, n, s1 - f, s1, -hd, hd, zs, zt, fc))
    # a TOP LIGHT (bandeira, 04/11/2026): a transom and a fixed pane over the
    # leaves; they keep what is under it
    from . import openfinish as OF
    th = OF.top_light(o)
    head, under = zt - f, zt
    ga, gb = s0 + fa, s1 - fb             # a pane's ends
    pe = o.get("_pane_end")
    if pe is not None:
        ga, gb = (float(pe), gb) if oe == "lo" else (ga, float(pe))
    if th:
        zl = zt - f - th
        parts.append(_box(p0, u, n, s0 + fa, s1 - fb, -hd, hd, zl - f, zl,
                          fc))
        # its panes (#31 A2): one, aligned over the mullions, or 2–4
        x = ga
        for c0, c1 in (OF.top_bars(o, s0 + fa, s1 - fb, f) if oe is None
                       else ()):
            parts.append(_box(p0, u, n, x, c0, -0.005, 0.005, zl, zt - f,
                              GLASS_COLOR))
            parts.append(_box(p0, u, n, c0, c1, -hd, hd, zl, zt - f, fc))
            x = c1
        parts.append(_box(p0, u, n, x, gb, -0.005, 0.005, zl, zt - f,
                          GLASS_COLOR))
        head, under = zl - f, zl
    if o["kind"] == "window":
        parts.append(_box(p0, u, n, s0 + fa, s1 - fb, -hd, hd, zs, zs + f,
                          fc))
        if o.get("op") in WIN_KINDS:      # sliding / casement / awning / pivot
            return [face for p in parts for face in p] + _window_leaves(
                o, p0, u, n, s0 + fa, s1 - fb, zs + f, head, wall)
        parts.append(_box(p0, u, n, ga, gb, -0.005, 0.005,
                          zs + f, head, GLASS_COLOR))
        bx, bz = OF.bars_of(o)
        if bx or bz:                      # a fixed one's glazing bars
            parts += OF.bars(p0, u, n, s0 + fa, s1 - fb, zs + f, head, 0.0,
                             bx, bz, fc)
    else:                                            # a door: its leaves
        # its SIDELIGHTS (#31, Drazen — 30/11/2026): fixed glass beside the
        # leaf, a mullion between, up to the head (or the top light's bar);
        # the leaves in what they leave
        lw, rw = OF.sides_of(o, f)
        la, lb = s0 + f, s1 - f
        if lw:
            parts += _sidelight(o, p0, u, n, la, la + lw, zs, head, hd, fc)
            parts.append(_box(p0, u, n, la + lw, la + lw + f, -hd, hd, zs,
                              head, fc))
            la += lw + f
        if rw:
            parts += _sidelight(o, p0, u, n, lb - rw, lb, zs, head, hd, fc)
            parts.append(_box(p0, u, n, lb - rw - f, lb - rw, -hd, hd, zs,
                              head, fc))
            lb -= rw + f
        parts += _door_leaves(o, p0, u, n, la, lb, zs + 0.01,
                              head, under, wall)
    return [face for p in parts for face in p]


#: a sidelight's bar between two of its panes (m, its face)
SIDE_BAR = 0.03


def _sidelight(o, p0, u, n, a, b, zs, zb, hd, fc) -> list:
    """One SIDELIGHT a..b (#31): its base — the frame's bottom rail, or a
    solid base («side_kick») — and its glass up to ``zb``, split into its
    panes («side_n») by bars."""
    from . import openfinish as OF
    zk = zs + max(FRAME, OF.side_kick(o))
    parts = [_box(p0, u, n, a, b, -hd, hd, zs, zk, fc)]
    H = zb - zk
    if H <= 0.05:
        return parts
    k = OF.side_panes(o)
    if (H - (k - 1) * SIDE_BAR) / k < 0.10:
        k = 1
    ph = (H - (k - 1) * SIDE_BAR) / k
    z = zk
    for i in range(k):
        z1 = z + ph
        parts.append(_box(p0, u, n, a, b, -0.005, 0.005, z, z1, GLASS_COLOR))
        if i < k - 1:
            parts.append(_box(p0, u, n, a, b, -0.02, 0.02, z1, z1 + SIDE_BAR,
                              fc))
        z = z1 + SIDE_BAR
    return parts


def _shaped_parts(o: dict, loop: list, p0, u, n, z0: float, wall,
                  fc) -> list:
    """A window with a SHAPE (shapes.py): its frame all round its outline
    (the outline and the outline taken in, side by side), glass in it. An
    arch / a pentagon with leaves: the leaves in the rectangle under the
    spring, a transom there, a fixed light over it (as the arched door)."""
    from . import shapes as SH
    hd = FRAME_DEPTH / 2
    f = FRAME
    inner = SH.inset(loop, f)
    k = len(loop)
    parts = [_sz_prism(p0, u, n, [loop[i], loop[(i + 1) % k],
                                  inner[(i + 1) % k], inner[i]], -hd, hd, fc)
             for i in range(k)]
    s0, s1 = o["pos"] - o["w"] / 2, o["pos"] + o["w"] / 2
    zs = z0 + float(o.get("sill", 0.0))
    zp = SH.spring(o, z0)
    if zp is not None and o.get("op") in WIN_KINDS \
            and zp - f - (zs + f) >= SH.MIN_RECT:
        parts.append(_box(p0, u, n, s0 + f, s1 - f, -hd, hd, zp - f, zp, fc))
        light = SH.clip_above(inner, zp + 0.001)     # (1 mm: no shared face)
        if light:
            parts.append(_sz_prism(p0, u, n, light, -0.005, 0.005,
                                   GLASS_COLOR))
        return [face for p in parts for face in p] + _window_leaves(
            o, p0, u, n, s0 + f, s1 - f, zs + f, zp - f, wall)
    parts.append(_sz_prism(p0, u, n, inner, -0.005, 0.005, GLASS_COLOR))
    return [face for p in parts for face in p]


ALU_COLOR = (0.23, 0.25, 0.27, 1.0)   # a glazed leaf's slim frame
ALU = 0.045                            # m, its face width


def _leaf(p0, u, n, a, b, c0, c1, za, zb, glass: bool,
          color=ALU_COLOR) -> list:
    """One leaf: solid wood, or GLAZED — a slim frame round a pane (dark:
    the curtain wall's look, his ask 2026-10-08; a window's: white)."""
    if not glass:
        return [_box(p0, u, n, a, b, c0, c1, za, zb, LEAF_COLOR)]
    f = min(ALU, (b - a) / 4, (zb - za) / 4)
    cm = (c0 + c1) / 2
    return [_box(p0, u, n, a, a + f, c0, c1, za, zb, color),
            _box(p0, u, n, b - f, b, c0, c1, za, zb, color),
            _box(p0, u, n, a + f, b - f, c0, c1, za, za + f * 2, color),
            _box(p0, u, n, a + f, b - f, c0, c1, zb - f, zb, color),
            _box(p0, u, n, a + f, b - f, cm - 0.004, cm + 0.004,
                 za + f * 2, zb - f, GLASS_COLOR)]


# ---- WINDOWS with leaves (his customers' ask, 2026-10-12 — PLANO_JANELAS.md)
WIN_LEAF = 0.025        # m, a window leaf's depth
WIN_COLOR = (0.93, 0.93, 0.91, 1.0)   # white aluminium (Brazil's usual)
WIN_KINDS = ("sliding", "casement", "awning", "pivot", "hung")
#: a sliding window's leaves, back (B) or front (F) track, left to right —
#: neighbours always in different tracks
WIN_TRACKS = {2: "BF", 3: "FBF", 4: "BFBF"}


def window_leaves(o: dict) -> int:
    """How many leaves a window of its type has: sliding 2–4, casement
    1–6, awning 1 — whatever the record says."""
    op = o.get("op")
    try:
        n = int(o.get("leaves") or 0)
    except (TypeError, ValueError):
        n = 0
    if op == "sliding":
        if o.get("louvred") is True:          # 3 (2 + 1) or 6 (4 + 2)
            return 6 if n >= 5 else 3
        return min(max(n or 2, 2), 4)
    if op == "casement":
        return min(max(n or 2, 1), CASEMENT_MAX)
    return 1


# ---- a CASEMENT's leaves, each fixed or hinged (2026-10-31, a YouTube ask:
# «more than two leaves… and if it is fixed or not» — PLANO_JANELAS_FOLHAS.md)
CASEMENT_MAX = 6
#: a leaf's role, left to right seen from inside: hinged on its Left, on its
#: Right, or Fixed
ROLES = ("L", "R", "F")
#: the roles nobody picked: pairs parting in the middle, the middle one
#: fixed when odd (the usual in Brazil and in Europe)
CASEMENT_ROLES = {1: "L", 2: "LR", 3: "LFR", 4: "LRLR", 5: "LRFLR",
                  6: "LRLRLR"}
LEAF_GAP = 0.005        # m, between two leaves meeting (and round a mullion)


def casement_roles(o: dict) -> str:
    """A casement window's leaves, one letter each (``ROLES``): «role1»…
    as picked, else the usual ones for its count. One leaf: its «swing»
    (the hinge picked before 2026-10-31) — older files draw the same."""
    k = window_leaves(dict(o, op="casement"))
    if k == 1:
        return "R" if o.get("swing") == "right" else "L"
    base = CASEMENT_ROLES[k]
    return "".join(o.get(f"role{i + 1}") if o.get(f"role{i + 1}") in ROLES
                   else base[i] for i in range(k))


def casement_layout(roles: str, a: float, b: float, mullion: float = FRAME,
                    gap: float = LEAF_GAP, shares=None) -> tuple:
    """Where the leaves go within ``a``..``b`` — ([(s0, s1, role)…],
    [(m0, m1) mullion…]): equal widths, or each leaf's share of the width
    (``shares``, 0…1; 0: it shares what the others leave — Hugo #83, a hinged
    leaf and a wider fixed one, 04/11/2026); a MULLION between two neighbours,
    except a pair L|R, which meets in the middle with no post (as the two
    leaves did before). No mullion either when the leaves would come out
    under 5 cm (a narrow window with many leaves)."""
    k = len(roles)
    pair = [roles[i] == "L" and roles[i + 1] == "R" for i in range(k - 1)]
    posts = pair.count(False)
    if (b - a - (k - 1) * gap - posts * mullion) / k < 0.05:
        mullion = 0.0
    room = b - a - (k - 1) * gap - posts * mullion
    widths = [room / k] * k
    asked = list(shares or ())[:k] + [0.0] * (k - len(shares or ()))
    if any(v > 0.0 for v in asked):
        free = sum(1 for v in asked if v <= 0.0)
        told = sum(v * (b - a) for v in asked)
        if free:
            rest = (room - told) / free
            got = [v * (b - a) if v > 0.0 else rest for v in asked]
        else:                            # every leaf told: in proportion
            got = [v * (b - a) * room / told for v in asked]
        if min(got) >= 0.05:             # (else: equal, as it can be built)
            widths = got
    leaves, mulls, s = [], [], a
    for i, r in enumerate(roles):
        lw = widths[i]
        leaves.append((s, s + lw, r))
        s += lw
        if i < k - 1:
            if not pair[i] and mullion > 0.0:
                mulls.append((s + gap / 2, s + gap / 2 + mullion))
                s += mullion
            s += gap
    return leaves, mulls


def _mbox(M, sa, sb, ca, cb, ta, tb, color) -> list:
    """A box given in ANY frame: ``M(s, c, t)`` → a world point; its faces
    turned outward whatever the frame's handedness (a tilted leaf)."""
    c = [M(sa, ca, ta), M(sb, ca, ta), M(sb, cb, ta), M(sa, cb, ta),
         M(sa, ca, tb), M(sb, ca, tb), M(sb, cb, tb), M(sa, cb, tb)]
    mid = tuple(sum(p[i] for p in c) / 8 for i in range(3))
    out = []
    for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
              (2, 3, 7, 6), (3, 0, 4, 7)):
        loop = [c[i] for i in q]
        a, b, d = loop[0], loop[1], loop[2]
        e1 = [b[i] - a[i] for i in range(3)]
        e2 = [d[i] - a[i] for i in range(3)]
        nrm = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2],
               e1[0] * e2[1] - e1[1] * e2[0])
        fc = [sum(p[i] for p in loop) / 4 - mid[i] for i in range(3)]
        if sum(nrm[i] * fc[i] for i in range(3)) < 0:
            loop.reverse()
        out.append({"loop": loop, "holes": [], "color": color})
    return out


def _window_leaves(o, p0, u, n, a, b, za, zb, wall) -> list:
    """A window's leaves as FACES (see ``_window_boxes``)."""
    out = []
    for x in _window_boxes(o, p0, u, n, a, b, za, zb, wall):
        out += x if isinstance(x, list) else [x]
    return out


def _window_boxes(o, p0, u, n, a, b, za, zb, wall) -> list:
    """A window's leaves within its frame's clear opening a..b, za..zb:
    SLIDING (2–4 glazed leaves in two tracks, 5 cm over each other — or
    LOUVRED, the veneziana), CASEMENT (1–2 hinged on the jambs, In / Out),
    AWNING (one, hinged at its top, pushed out) or PIVOT (the basculante)
    — shown as open as «Open» says."""
    from . import openfinish as OF
    op, k = o.get("op"), window_leaves(o)
    opn = opened(o)
    d, g = WIN_LEAF, 0.003
    wc = OF.frame_rgb(o, WIN_COLOR)          # its colour chip (2026-10-27)
    so = -door_side(dict(o, out=False), wall)        # + = to the outside
    if op == "sliding" and o.get("louvred") is True:        # a veneziana
        return OF.louvred_window(o, p0, u, n, so, a, b, za, zb, opn, wc)
    if op == "pivot":                                       # a basculante
        return OF.pivot_panes(o, p0, u, n, a, b, za, zb, so, opn, wc,
                              GLASS_COLOR)
    bx, bz = OF.bars_of(o)

    def glazing(fp0, fu, fn, sa, sb, zz0, zz1, cm=0.0):
        # the bars on a leaf's pane (where ``_leaf`` leaves it)
        if not (bx or bz):
            return []
        fr = min(ALU, (sb - sa) / 4, (zz1 - zz0) / 4)
        return OF.bars(fp0, fu, fn, sa + fr, sb - fr, zz0 + fr * 2, zz1 - fr,
                       cm, bx, bz, wc)
    if op == "hung":
        # a SASH window (guilhotina, 04/11/2026): the upper leaf in the back
        # track, the lower one in the front track, lifted by «Open»
        mid, lap = (za + zb) / 2, 0.02
        run = opn * max(mid - za - lap, 0.0)
        cb, cf = -g - d / 2, g + d / 2
        return (_leaf(p0, u, n, a, b, -g - d, -g, mid - lap, zb, True, wc)
                + _leaf(p0, u, n, a, b, g, g + d, za + run, mid + lap + run,
                        True, wc)
                + glazing(p0, u, n, a, b, mid - lap, zb, cb)
                + glazing(p0, u, n, a, b, za + run, mid + lap + run, cf))
    if op == "sliding":
        lap = 0.05
        lw = (b - a + (k - 1) * lap) / k
        tracks = WIN_TRACKS[k]
        # which leaves slide, and which way: 2 — the front one left, over
        # the back one; 3 — the first one right, over the middle one, up
        # to just short of the third (the same track); 4 — the second one
        # left over the first, the third right under the fourth (never two
        # in one track over each other: coplanar faces flicker)
        moves = {2: {1: -1}, 3: {0: 1}, 4: {1: -1, 2: 1}}[k]
        run = lw - lap if k != 3 else lw - 2 * lap - 0.005
        out = []
        for i in range(k):
            s0 = a + i * (lw - lap)
            s = moves.get(i, 0) * opn * run
            c0, c1 = (g, g + d) if tracks[i] == "F" else (-g - d, -g)
            out += _leaf(p0, u, n, s0 + s, s0 + lw + s, c0, c1, za, zb, True,
                         wc)
            out += glazing(p0, u, n, s0 + s, s0 + lw + s, za, zb,
                           (c0 + c1) / 2)
        return out
    if op == "casement":
        side = door_side(o, wall)
        th = opn * math.pi / 2
        F = _Frame(p0, u, n)
        kind, hw = OF.handle_of(o), OF.hw_rgb(o)
        zh = (za + zb) / 2

        def lever(fr, back, length):
            # a small lever on the ROOM side, by the leaf's free edge
            ins = -so * (-1.0 if back else 1.0)
            return OF.handle(fr, length - 0.035, ins * d / 2, ins, zh, kind,
                             hw, small=True)
        # each leaf by its role (2026-10-31): a fixed one stays shut, with
        # no lever; a MULLION in the frame's colour between two that are
        # not a pair (1 and 2 leaves come out as they always did)
        roles = casement_roles(o)
        leaves, mulls = casement_layout(roles, a, b,
                                        shares=OF.leaf_shares(o, len(roles)))
        fc, hd = OF.frame_rgb(o, FRAME_COLOR), FRAME_DEPTH / 2
        out = [_box(p0, u, n, m0, m1, -hd, hd, za, zb, fc) for m0, m1 in mulls]
        for i, (s0, s1, r) in enumerate(leaves):
            if r == "F":
                out += _leaf(p0, u, n, s0, s1, -d / 2, d / 2, za, zb, True, wc)
                out += glazing(p0, u, n, s0, s1, za, zb)
                continue
            back = r == "R"
            fr = F.turned(s1 if back else s0, back, side, th)
            out += _leaf(fr.p0, fr.u, fr.n, 0.0, s1 - s0, -d / 2, d / 2, za,
                         zb, True, wc)
            out += glazing(fr.p0, fr.u, fr.n, 0.0, s1 - s0, za, zb)
            if not (back and i and roles[i - 1] == "L"):   # a pair: one lever
                out += lever(fr, back, s1 - s0)
        return out
    # AWNING: hinged at its top, the bottom pushed OUT (up to 35°)
    th = opn * math.radians(35)
    H = zb - za

    def M(s, c, t):
        # t: 0 at the hinge (top) … H at the bottom edge, down the leaf
        cc = c * math.cos(th) + t * math.sin(th) * so
        zz = zb - t * math.cos(th) + c * math.sin(th) * so
        return (p0[0] + u[0] * s + n[0] * cc, p0[1] + u[1] * s + n[1] * cc,
                zz)
    f = min(ALU, (b - a) / 4, H / 4)
    out = []
    for sa, sb, ta, tb in ((a, a + f, 0, H), (b - f, b, 0, H),
                           (a + f, b - f, 0, f), (a + f, b - f, H - 2 * f, H)):
        out += _mbox(M, sa, sb, -d / 2, d / 2, ta, tb, wc)
    out += _mbox(M, a + f, b - f, -0.004, 0.004, f, H - 2 * f, GLASS_COLOR)
    return out


def opened(o: dict) -> float:
    """How open a door is shown: 0 closed … 1 wide open (the library's
    «Open» slider, 2026-10-08)."""
    try:
        return min(max(float(o.get("open", 0.0)), 0.0), 1.0)
    except (TypeError, ValueError):
        return 0.0


def _swung(p0, u, n, hinge_s, back: bool, inside: float, theta: float,
           length, za, zb, o: dict | None = None, handle: bool = True) -> list:
    """A hinged leaf turned ``theta`` radians from closed, about its hinge
    on the wall's centre line, towards the inside — its style, colour and
    handle (both faces, by its free edge) from ``o`` (openfinish.py); the
    old plain wooden box when ``o`` says nothing."""
    from . import openfinish as OF
    o = o or {}
    F = _Frame(p0, u, n).turned(hinge_s, back, inside, theta)
    style = OF.leaf_style(o)
    if style == "glass":                     # a french door (porta-balcão)
        faces = [f for bx in _leaf(F.p0, F.u, F.n, 0.0, length, -LEAF / 2,
                                   LEAF / 2, za, zb, True,
                                   OF.frame_rgb(o, ALU_COLOR)) for f in bx]
    else:
        faces = OF.leaf(F, 0.0, length, -LEAF / 2, LEAF / 2, za, zb, style,
                        OF.leaf_rgb(o, LEAF_COLOR), GLASS_COLOR,
                        pat=OF.leaf_pat(o))
    kind = OF.handle_of(o)
    if handle and kind != "none":
        zh = za - 0.01 + OF.HANDLE_Z
        s = length - (0.065 if kind != "pull" else 0.08)
        # (on the leaf's face: the rosette is clear of the panels, which
        # stop 11 cm from the edge; the lever runs 3 mm over them)
        for sign in (1.0, -1.0):
            faces += OF.handle(F, s, sign * LEAF / 2, sign, zh, kind,
                               OF.hw_rgb(o))
    return faces


def _room(wall, a, b) -> tuple:
    """How far a sliding leaf may run past ``a`` (back) and ``b`` (on)
    and stay in its wall — 10 cm short of the wall's ends (seen
    2026-10-08: a door near a corner slid its leaf out of the house)."""
    if wall is None:
        return 1e9, 1e9
    L = W.centre(wall).L
    return max(a - 0.10, 0.0), max(L - b - 0.10, 0.0)


def _door_leaves(o, p0, u, n, a, b, za, zb, zt, wall) -> list:
    """A door's leaves between ``a`` and ``b`` along the wall (its clear
    opening), ``za``..``zb`` high — by its type (``op``, ``leaves``,
    ``leaf``: solid | panels | half | glass) and how open it is shown
    (``open``) — its colours and handles (openfinish.py)."""
    from . import openfinish as OF
    if o.get("op") == "garage":
        return _garage_leaves(o, p0, u, n, a, b, za, zb, zt, wall)
    two = int(o.get("leaves", 1) or 1) == 2
    op = opened(o)
    if o.get("leaf") == "glass" and o.get("op") == "sliding":
        return _glass_leaves(o, p0, u, n, a, b, za, zb, zt, wall, two)
    if o.get("op") != "sliding":
        inside = door_side(o, wall)
        th = op * math.pi / 2                       # up to 90°, inwards
        if not two:
            left = o.get("swing", "left") == "left"
            return [_swung(p0, u, n, a if left else b, not left, inside,
                           th, b - a, za, zb, o)]
        half = (b - a) / 2 - 0.0025                  # a pair, 5 mm apart
        # (a pair: the handle on the first leaf only — the active one)
        return [_swung(p0, u, n, a, False, inside, th, half, za, zb, o),
                _swung(p0, u, n, b, True, inside, th, half, za, zb, o,
                       handle=False)]
    style = OF.leaf_style(o)
    lc, hw, kind = OF.leaf_rgb(o, LEAF_COLOR), OF.hw_rgb(o), OF.handle_of(o)
    pat = OF.leaf_pat(o)                    # (a pattern leaf's — P3 D5)
    F = _Frame(p0, u, n)
    zh = za - 0.01 + OF.HANDLE_Z

    def pull(s, c_face, sign):
        return OF.handle(F, s, c_face, sign, zh, kind, hw, small=True)
    if two:
        # two leaves parting in the middle, each in its own track within
        # the frame's depth, overlapping 5 cm when closed — open, they run
        # into the wall; a pull on each one's free face, by the middle
        m, lap = (a + b) / 2, 0.025
        g = 0.003
        back, on = _room(wall, a, b)
        sl, sr = min(op * (m - a), back), min(op * (m - a), on)
        return [OF.leaf(F, a - sl, m + lap - sl, -LEAF - g, -g, za, zb, style,
                        lc, GLASS_COLOR, pat=pat)
                + pull(m + lap - sl - 0.08, -LEAF - g, -1.0),
                OF.leaf(F, m - lap + sr, b + sr, g, LEAF + g, za, zb, style,
                        lc, GLASS_COLOR, pat=pat)
                + pull(m - lap + sr + 0.08, LEAF + g, 1.0)]
    if door_pocket(o):
        # ONE leaf running INTO the wall, in its middle (a pocket door,
        # Scrigno — support #114, 22/11/2026); its pull on both faces, by
        # the edge that leads as it shuts
        d = pocket_half(wall)
        s0, s1 = pocket_leaf(o, wall, a, b, op)
        left = o.get("swing", "left") == "left"
        edge = s1 - 0.08 if left else s0 + 0.08
        leaf = OF.leaf(F, s0, s1, -d, d, za, zb, style, lc, GLASS_COLOR,
                       pat=pat)
        # (run into the wall, its pulls with it: never one standing out of
        # the wall's face — the real ones are flush)
        if (edge >= a + 0.03) if left else (edge <= b - 0.03):
            leaf += pull(edge, d, 1.0) + pull(edge, -d, -1.0)
        return [leaf]
    # one leaf on the inside face, on a rail that runs on past the side it
    # slides to — the length of the leaf again
    t = float(wall["t"]) / 2 if wall else FRAME_DEPTH / 2
    side = door_side(o, wall)
    c0, c1 = sorted((side * (t + 0.005), side * (t + 0.005 + LEAF)))
    lap = 0.05                                       # over the jambs
    w = b - a + 2 * lap
    left = o.get("swing", "left") == "left"
    back, on = _room(wall, a - lap, b + lap)
    run = min(w, back if left else on)        # the rail stays on its wall
    s = op * run * (-1.0 if left else 1.0)
    if side > 0:
        leaf = OF.leaf(F, a - lap + s, b + lap + s, c0, c1, za, zt + 0.005,
                       style, lc, GLASS_COLOR, pat=pat)
    else:
        # on the wall's other face («Opens» Out, #113 — or a wall drawn the
        # other way): the leaf built turned half round, so its face (a
        # barn's boards) looks away from the wall and its back (the ledges,
        # the braces) towards it, as on the inside
        Fr = _Frame(p0, (-u[0], -u[1]), (-n[0], -n[1]))
        leaf = OF.leaf(Fr, -(b + lap + s), -(a - lap + s), -c1, -c0, za,
                       zt + 0.005, style, lc, GLASS_COLOR, pat=pat)
    # its pull on the ROOM face, by the edge that leads as it closes
    room = c1 if side > 0 else c0
    leaf += pull(b + lap + s - 0.08 if left else a - lap + s + 0.08, room,
                 side)
    r0, r1 = (a - lap - run, b + lap) if left else (a - lap, b + lap + run)
    rc0, rc1 = sorted((side * (t + 0.002), side * (t + 0.002 + RAIL)))
    rail = _box(p0, u, n, r0, r1, rc0, rc1, zt + 0.01, zt + 0.01 + RAIL,
                OF.frame_rgb(o, FRAME_COLOR))
    return [leaf, rail]


# ---- GARAGE DOORS (Badis, 2026-10-18) ----------------------------------------------------
GARAGE_KINDS = ("sectional", "rollup", "tilt")
GARAGE_COLOR = (0.84, 0.85, 0.86, 1.0)      # painted steel
#: its FINISH (his ask, 2026-10-18: «o visual é tudo» — the thumbnail's
#: close-up): the colour, and wood laid as horizontal planks
GARAGE_FINISH = {"steel": GARAGE_COLOR,
                 "white": (0.93, 0.93, 0.91, 1.0),
                 "anthracite": (0.20, 0.22, 0.24, 1.0),
                 "wood": (0.56, 0.38, 0.24, 1.0)}
GARAGE_PLANK = 0.14                          # m, a wood finish's planks


def garage_finish(o: dict) -> str:
    f = o.get("gfinish")
    return f if f in GARAGE_FINISH else "steel"


def rib_colour(o: dict) -> tuple:
    """An up-and-over's ribs: anthracite over a light or wood panel, steel
    over an anthracite one — two colours."""
    return GARAGE_FINISH["steel" if garage_finish(o) == "anthracite"
                         else "anthracite"]
GARAGE_BOX = 0.30                            # m, a roll-up's box (inside)
GARAGE_GUIDE = 0.06                          # m, its guides


def garage_kind(o: dict) -> str:
    k = o.get("garage")
    return k if k in GARAGE_KINDS else "sectional"


def _garage_leaves(o, p0, u, n, a, b, za, zb, zt, wall) -> list:
    """A GARAGE door in its frame's clear opening ``a``..``b``,
    ``za``..``zb``: SECTIONAL (horizontal panels, ~50 cm each), ROLL-UP
    (8 cm slats, a box and guides on the inside face) or UP-AND-OVER (one
    panel with ribs). «Open» lifts it: what is left shows at the top.

    The panels / slats stand 5 mm proud of a backing plate on each face —
    the grooves read as lines, and nothing is coplanar."""
    kind = garage_kind(o)
    col = GARAGE_FINISH[garage_finish(o)]
    H = zb - za
    # the bottom edge, lifted — an up-and-over is built shut and then
    # TURNED (below)
    lo = za if kind == "tilt" else za + opened(o) * H * 0.92
    d = 0.02                                  # half the leaf's depth
    out = []
    # a ROW OF WINDOWS across its top (a sectional / up-and-over): the
    # panes, and the leaf cut round them
    wins = []
    if o.get("gwin") and kind != "rollup" and b - a > 1.0 and H > 1.2:
        wh = min(0.36, H * 0.17)
        w1 = zb - 0.10
        w0 = w1 - wh
        k = max(3, round((b - a) / 0.62))
        pitch = (b - a) / k
        ww = pitch * 0.68
        wins = [(a + pitch * (i + 0.5) - ww / 2, a + pitch * (i + 0.5)
                 + ww / 2, w0, w1) for i in range(k)]

    def cut(sa, sb, z0, z1):
        """The rectangle less the windows: [(sa, sb, z0, z1)]."""
        if z1 - z0 < 1e-4:
            return []
        hits = [w for w in wins if w[2] < z1 - 1e-6 and w[3] > z0 + 1e-6]
        if not hits:
            return [(sa, sb, z0, z1)]
        bz0 = max(z0, min(w[2] for w in hits))
        bz1 = min(z1, max(w[3] for w in hits))
        pieces = [(sa, sb, z0, bz0), (sa, sb, bz1, z1)]
        x = sa
        for w in sorted(hits):
            pieces.append((x, w[0], bz0, bz1))
            x = w[1]
        pieces.append((x, sb, bz0, bz1))
        return [q for q in pieces if q[1] - q[0] > 1e-4 and q[3] - q[2] > 1e-4]

    def boxes(sa, sb, c0, c1, z0, z1, colour=None):
        for q in cut(sa, sb, z0, z1):
            out.append(_box(p0, u, n, q[0], q[1], c0, c1, q[2], q[3],
                            colour or col))
    if lo < zb - 0.01:
        for w in wins:
            if w[3] > lo:
                # the pane in the middle of the leaf, and a slim frame face
                # (1 mm in from the hole's sides: nothing coplanar)
                out.append(_box(p0, u, n, w[0] + 0.001, w[1] - 0.001,
                                -0.004, 0.004, max(w[2], lo) + 0.001,
                                w[3] - 0.001, GLASS_COLOR))
    if kind == "tilt":
        # one panel, ribs up its outside face every ~60 cm — in a second
        # colour (his ask, 2026-10-17: «two colours give it more design»)
        if lo < zb - 0.01:
            boxes(a, b, -d, d, lo, zb)
        side = -door_side(dict(o, out=False), wall)   # the street side
        k = max(2, round((b - a) / 0.6))
        for i in range(1, k):
            s = a + (b - a) * i / k
            c0, c1 = sorted((side * d, side * (d + 0.015)))
            if lo < zb - 0.01:
                boxes(s - 0.03, s + 0.03, c0, c1, lo, zb, rib_colour(o))
        out = [x for x in out if x]
        return _tilted(out, p0, n, side, za, zb, opened(o))
    # the backing plate, 1 mm short of the jambs and 5 mm in from each face
    if lo < zb - 0.01:
        boxes(a + 0.001, b - 0.001, -d + 0.005, d - 0.005, lo, zb)
    if kind == "rollup":
        step, gap = 0.08, 0.004
    elif garage_finish(o) == "wood":                  # planks
        step, gap = H / max(3, round(H / GARAGE_PLANK)), 0.005
    else:
        step, gap = H / max(3, round(H / 0.55)), 0.006
    z = zb
    while z - step > za - 1e-6:                  # from the top down
        z0, z1 = z - step, z
        if z1 <= lo + 1e-6:
            break
        boxes(a, b, -d, d, max(z0, lo) + gap / 2, z1 - gap / 2)
        z = z0
    if kind == "rollup":
        # its box over the opening and its guides, on the inside face
        t = float(wall["t"]) / 2 if wall else FRAME_DEPTH / 2
        side = door_side(dict(o, out=False), wall)
        c0, c1 = sorted((side * (t + 0.002), side * (t + 0.002 + GARAGE_BOX)))
        out.append(_box(p0, u, n, a - GARAGE_GUIDE, b + GARAGE_GUIDE, c0, c1,
                        zt + 0.002, zt + 0.002 + GARAGE_BOX, col))
        g0, g1 = sorted((side * (t + 0.002),
                         side * (t + 0.002 + GARAGE_GUIDE)))
        for s0 in (a - GARAGE_GUIDE, b):
            out.append(_box(p0, u, n, s0, s0 + GARAGE_GUIDE, g0, g1, za, zt,
                            col))
    return out


#: an up-and-over turns about a pivot this far down from its top: open,
#: it lies flat under the head, a third of it out over the drive
TILT_PIVOT = 2 / 3


def _tilted(boxes, p0, n, side, za, zb, op) -> list:
    """An UP-AND-OVER door ``op`` open (his ask, 2026-10-17: half open
    for the picture): the shut panel turned about a level pivot on the
    wall's centre line, its bottom swinging out to the street (``side``)
    and its top running in under the head — a rigid turn, so every face
    stays outward."""
    if op <= 0.0:
        return boxes
    H = zb - za
    sp = TILT_PIVOT * H
    th = op * math.pi / 2
    co, si = math.cos(th), math.sin(th)
    z0 = zb - sp                                  # the pivot, shut
    zp = zb - sp * co - 0.05 * si                 # …and rising as it opens

    def turn(p):
        c = (p[0] - p0[0]) * n[0] + (p[1] - p0[1]) * n[1]
        x, y = c * side, p[2] - z0
        x2, y2 = x * co - y * si, x * si + y * co
        dc = x2 * side - c
        return (p[0] + n[0] * dc, p[1] + n[1] * dc, zp + y2)
    return [[dict(f, loop=[turn(p) for p in f["loop"]],
                  holes=[[turn(p) for p in h] for h in f.get("holes", [])])
             for f in box] for box in boxes]


def _glass_leaves(o, p0, u, n, a, b, za, zb, zt, wall, two) -> list:
    """A GLAZED sliding door: its leaves in two tracks within the frame —
    one fixed pane and one sliding over it (in the track on the side it
    «Opens» to), or two sliding apart from the middle — the curtain
    wall's look."""
    from . import openfinish as OF
    g, d = 0.003, LEAF
    op = opened(o)
    m, lap = (a + b) / 2, 0.025
    ac = OF.frame_rgb(o, ALU_COLOR)          # its colour chip (2026-10-27)
    F = _Frame(p0, u, n)
    zh = za - 0.01 + OF.HANDLE_Z

    def pull(s, c_face, sign):               # on the leaf's stile
        return [OF.handle(F, s, c_face, sign, zh, OF.handle_of(o),
                          OF.hw_rgb(o))]
    if door_leaves(o) >= 3:
        # 3 / 4 / 6 panes in two tracks (his ask, 21/11/2026): a pull on
        # each moving one, by the edge that opens
        out = []
        for s0, s1, tr, mv in door_panes(o, a, b, op):
            c0, c1 = (g, d + g) if tr == "F" else (-d - g, -g)
            out += _leaf(p0, u, n, s0, s1, c0, c1, za, zb, True, ac)
            if mv:
                edge = s1 - ALU / 2 if mv < 0 else s0 + ALU / 2
                out += pull(edge, c1 if tr == "F" else c0,
                            1.0 if tr == "F" else -1.0)
        return out
    if two:                                  # open: into the wall
        back, on = _room(wall, a, b)
        sl, sr = min(op * (m - a), back), min(op * (m - a), on)
        return (_leaf(p0, u, n, a - sl, m + lap - sl, -d - g, -g, za, zb,
                      True, ac)
                + _leaf(p0, u, n, m - lap + sr, b + sr, g, d + g, za, zb,
                        True, ac)
                + pull(m + lap - sl - ALU / 2, -d - g, -1.0)
                + pull(m - lap + sr + ALU / 2, d + g, 1.0))
    # one: the fixed pane on the side it slides TO, the moving one in the
    # front track, sliding over it
    left = o.get("swing", "left") == "left"
    s = op * (m - a) * (-1.0 if left else 1.0)
    fixed = (a, m + lap) if left else (m - lap, b)
    moving = (m - lap + s, b + s) if left else (a + s, m + lap + s)
    edge = moving[1] - ALU / 2 if left else moving[0] + ALU / 2
    # the moving pane on the side it «Opens» to — the wall's inside, or
    # its outside (support #113, 19/11/2026); the fixed one behind it
    k = door_side(o, wall)
    return (_leaf(p0, u, n, *fixed, *sorted((-k * (d + g), -k * g)), za, zb,
                  True, ac)
            + _leaf(p0, u, n, *moving, *sorted((k * g, k * (d + g))), za, zb,
                    True, ac)
            + pull(edge, k * (d + g), k))


# ---- roofs ---------------------------------------------------------------------------
#: a roof: {"type": "roof", "kind": "gable" | "hip" | "flat" | "shed" |
#:   "hidden", "corners": its outline (a pitched roof: a rectangle, 4
#:   corners), "slope" (°), "overhang" (the eaves'), "go" (the gable
#:   ends'), "t" (thickness; a hidden roof's: its slab), "ridge": "long" |
#:   "short" (a gable's), "fall": "right" | "left" (the low side of a
#:   shed / a one-slope hidden roof), "slopes": 1 | 2 (a hidden roof's),
#:   "parapet" (m over a flat roof, 0 = none; a hidden roof's when not
#:   "pauto"), "pauto" (a hidden roof's parapet just hides its ridge),
#:   "pt" (the parapet's thickness), "gutter" (a hidden roof's gutter
#:   width), "zmode": "walls" | "own", "zh" (own: its eaves' height over
#:   the level's floor)} — it rests on the top of its level's walls, or
#:   at its own height (a lean-to lower than the house — Badis,
#:   2026-10-18: then it fills no wall under it), "slope2" (a rectangular
#:   gable's other side, ° — none: both at "slope"; Marec, 2026-11-02),
#:   "eave2" (a rectangular gable's other eave, m higher (+) or lower (−)
#:   than its first — none: both on the walls' top; Marec, 2026-11-02).
ROOF_KINDS = ("gable", "hip", "flat", "shed", "hidden")
ROOF_COLOR = (0.66, 0.36, 0.27, 1.0)       # tiles
FLAT_COLOR = (0.72, 0.73, 0.74, 1.0)       # a flat roof (concrete)
GABLE_COLOR = (0.88, 0.86, 0.82, 1.0)      # the gable walls (as walls)
SHEET_COLOR = (0.60, 0.63, 0.66, 1.0)      # a hidden roof's sheets
GUTTER_COLOR = (0.50, 0.53, 0.57, 1.0)     # its gutter (sheet metal)
#: METAL SHEETS on a slope (R3 lot 4 — roofmetal.py): the «Metal sheets»
#: part; their ribs (real ribs) a hair apart — never counted as its area
METAL_COLOR = (0.69, 0.71, 0.73, 1.0)
METAL_RIB_COLOR = (0.69, 0.71, 0.731, 1.0)
SHEET_T = 0.05             # a hidden roof's sheets (metal, fibre cement)
#: the roofs built IN LAYERS (PLANO_TELHADO_CAMADAS, his OK 2026-11-02):
#: the ones swept along their ridge — the others solid for now
LAYERED_ROOFS = ("gable", "shed", "butterfly", "hip")
#: a framed roof core's rafters and ridge board (step 2b): their own colour
#: — nothing chosen for the core, they wear pine / steel (materials.paint)
RAFTER_COLOR = (0.80, 0.70, 0.45, 1.0)
#: a framed roof's boards at its eaves (his question, 2026-11-02 — «is it
#: open?»): the FASCIA closing the core at each eave, the SOFFIT under the
#: overhang, the BLOCKING on the eave walls' tops — wood, as the rafters
BLOCK_COLOR = (0.78, 0.68, 0.45, 1.0)
FASCIA_T = 0.025                 # a fascia board, across
SOFFIT_T = 0.012                 # a soffit board


def roof_layer_color(i: int) -> tuple:
    """A layered roof's layer i (top → bottom): the top one the tiles'
    (``ROOF_COLOR`` — its «Covering», as on every roof), the others a
    timber tone a hair apart (``materials.paint`` tells them apart)."""
    if i == 0:
        return ROOF_COLOR
    return (0.80, 0.70, round(0.55 - 0.001 * i, 3), 1.0)


def roof_layer_of_color(color) -> int | None:
    c = tuple(round(v, 3) for v in (color or ())[:3])
    for i in range(W.MAX_LAYERS):
        if c == tuple(round(v, 3) for v in roof_layer_color(i)[:3]):
            return i
    return None


def roof_layers(r: dict) -> list:
    """A roof's layers, TOP → BOTTOM (the covering first) — a plain one:
    its one core."""
    got = r.get("layers")
    if isinstance(got, list) and len(got) > 1:
        return got
    return [{"id": "core", "name": "", "t": float(r.get("t", 0.20)),
             "role": "core"}]


def layered_roof(r: dict) -> bool:
    """Built in its layers: one of ``LAYERED_ROOFS`` (a gable on a
    rectangle) with layers of its own — or a frame (rafters: its core
    alone, the skeleton)."""
    from .framing import clean_frame
    k = r.get("kind")
    return k in LAYERED_ROOFS and (len(roof_layers(r)) > 1
                                   or clean_frame(r.get("frame")))\
        and (k not in ("gable", "hip") or pitched_plan(r) == "rect")
GUTTER_DEPTH = 0.15        # its gutter, inside
PARAPET_CLEAR = 0.10       # an «Auto» parapet: this much over the ridge


def rect_frame(corners):
    """(centre, unit along the first side, half-length, unit across,
    half-width) of a 4-corner rectangle outline."""
    c = [tuple(p) for p in corners]
    cx = sum(p[0] for p in c) / 4
    cy = sum(p[1] for p in c) / 4
    e0 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    e1 = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    a, b = math.hypot(*e0), math.hypot(*e1)
    u0 = (e0[0] / a, e0[1] / a) if a > 1e-9 else (1.0, 0.0)
    return (cx, cy), u0, a / 2, (-u0[1], u0[0]), b / 2


def _sweep(section, x0, x1, P, color, skip=()) -> list:
    """A section (y, z), counter-clockwise, swept along x from x0 to x1:
    its two caps and its sides, outward — the side of edge i (section[i] →
    section[i + 1]) left out when i is in ``skip``."""
    faces = [{"loop": [P(x1, y, z) for y, z in section], "holes": [],
              "color": color},
             {"loop": [P(x0, y, z) for y, z in reversed(section)],
              "holes": [], "color": color}]
    n = len(section)
    for i in range(n):
        if i in skip:
            continue
        (py, pz), (qy, qz) = section[i], section[(i + 1) % n]
        faces.append({"loop": [P(x0, py, pz), P(x0, qy, qz), P(x1, qy, qz),
                               P(x1, py, pz)], "holes": [], "color": color})
    return faces


def _faces(raw, color) -> list:
    return [dict(f, color=color) if isinstance(f, dict) else
            {"loop": f, "holes": [], "color": color} for f in raw]


def pitched_plan(r: dict) -> str:
    """A hip / gable roof's plan: "rect" (4 corners at right angles —
    built here), "l" (roof_l.py) or "any" (roof_any.py)."""
    from . import roof_any, roof_l
    cs = r.get("corners") or []
    if roof_any.is_rect(cs):
        return "rect"
    return "l" if roof_l.is_l(cs) else "any"


def roof_plan_lines(r: dict) -> list:
    """The hips, valleys and ridges in plan of a roof that is not a
    rectangle ([] for one)."""
    if r.get("kind") not in ("gable", "hip"):
        return []
    plan = pitched_plan(r)
    if plan == "rect":
        return []
    from . import roof_any, roof_l
    return roof_l.plan_lines(r) if plan == "l" else roof_any.plan_lines(r)


def roof_gable_sides(r: dict) -> set:
    """The gable ends (stored corners' sides) of a gable roof that is not
    a rectangle."""
    if r.get("kind") != "gable":
        return set()
    from . import roof_any, roof_l
    return roof_l.gable_sides(r) if pitched_plan(r) == "l" \
        else roof_any.gable_sides(r)


def gable_ridge(r: dict, B: float):
    """A rectangular gable's two slopes (tan, on −y and on +y across the
    ridge) and where its ridge stands across (y, 0 = the middle): with a
    "slope2" the steeper side is the shorter one, the ridge off the middle
    — both slopes still meet the eaves at one height, unless an "eave2"
    lifts one side (``gable_eaves``)."""
    t1 = math.tan(math.radians(float(r.get("slope", 30.0))))
    s2 = r.get("slope2")
    t2 = t1 if s2 is None else math.tan(math.radians(float(s2)))
    h1, h2 = gable_eaves(r, B)
    return t1, t2, (B * (t2 - t1) + h2 - h1) / (t1 + t2)


def gable_frame(r: dict):
    """A rectangular gable's frame, as ``_roof_faces`` builds it: (centre,
    ux along the ridge, uy across, A half its length, B half its
    width)."""
    (cx, cy), u0, ha, v0, hb = rect_frame(r["corners"])
    along = ha >= hb
    if r.get("ridge", "long") == "short":
        along = not along
    ux, A, B = (u0, ha, hb) if along else (v0, hb, ha)
    return (cx, cy), ux, (-ux[1], ux[0]), A, B


RIDGE_IN = "The ridge stays inside the roof — at most 9/10 of the way to an eave"
SLOPES = "A pitched roof needs a slope of 5° to 75°"


def gable_ridge_moved(r: dict, dy: float, dz: float):
    """(record, why not): a rectangular gable's RIDGE moved ``dy`` across
    and ``dz`` up (TELHADOS 2 R3 lot 3 — its grip): its eaves stay where
    they are, each side's slope follows — "slope" the −y side, "slope2"
    the other (none when both are the same)."""
    _c, _ux, _uy, _A, B = gable_frame(r)
    _t1, _t2, ym = gable_ridge(r, B)
    h1, h2 = gable_eaves(r, B)
    t1 = math.tan(math.radians(float(r.get("slope", 30.0))))
    H = h1 + (B + ym) * t1 + float(dz)       # the ridge over the walls' top
    y = ym + float(dy)
    if abs(y) > 0.9 * B + 1e-9:
        return r, RIDGE_IN
    a1, a2 = H - h1, H - h2
    if a1 <= 1e-6 or a2 <= 1e-6:
        return r, SLOPES
    s1 = math.degrees(math.atan(a1 / (B + y)))
    s2 = math.degrees(math.atan(a2 / (B - y)))
    if not (5.0 - 1e-6 <= s1 <= 75.0 + 1e-6
            and 5.0 - 1e-6 <= s2 <= 75.0 + 1e-6):
        return r, SLOPES
    new = dict(r, slope=round(s1, 4))
    if abs(s2 - s1) < 0.005:
        new.pop("slope2", None)              # both the same: one slope
    else:
        new["slope2"] = round(s2, 4)
    return new, None


RECT_ONLY = ("shed", "butterfly", "mansard")


def roof_corner_moved(r: dict, i: int, dx: float, dy: float):
    """(record, why not): a roof's corner ``i`` moved (R3 lot 3 — its
    grip). A gable, a hip, a flat roof: the corner goes where it is put
    (the outline any shape — the skeleton remade). A shed, a butterfly, a
    mansard (rectangles only): its two sides follow — still a rectangle,
    the opposite corner where it is."""
    pts = [list(map(float, p)) for p in r.get("corners") or []]
    if not 0 <= i < len(pts):
        return r, "Gone"
    if r.get("kind") in RECT_ONLY:
        if len(pts) != 4:
            return r, "Gone"
        _c, u, _ha, v, _hb = rect_frame(pts)
        o = pts[(i + 2) % 4]

        def loc(q):
            return ((q[0] - o[0]) * u[0] + (q[1] - o[1]) * u[1],
                    (q[0] - o[0]) * v[0] + (q[1] - o[1]) * v[1])
        pu, pv = loc(pts[i])
        a, b = loc((pts[i][0] + dx, pts[i][1] + dy))
        if a * pu <= 0 or b * pv <= 0 or abs(a) < 1.0 or abs(b) < 1.0:
            return r, "The sides would cross"
        for j in ((i + 1) % 4, (i + 3) % 4):
            cu, cv = loc(pts[j])
            nu = a if abs(cu - pu) < abs(cv - pv) else cu
            nv = b if abs(cv - pv) < abs(cu - pu) else cv
            pts[j] = [o[0] + u[0] * nu + v[0] * nv,
                      o[1] + u[1] * nu + v[1] * nv]
        pts[i] = [o[0] + u[0] * a + v[0] * b, o[1] + u[1] * a + v[1] * b]
    else:
        pts[i] = [pts[i][0] + dx, pts[i][1] + dy]
    pts = [[round(p[0], 4), round(p[1], 4)] for p in pts]
    try:
        from shapely.geometry import Polygon
        pg = Polygon(pts)
        if not pg.is_valid or pg.area < 1.0:
            return r, "The sides would cross"
    except Exception:  # noqa: BLE001
        return r, "Not a roof outline"
    new = dict(r, corners=pts)
    if len(pts) != 4 or pitched_plan(new) != "rect":
        for k in ("slope2", "eave2"):        # (a rectangle's own)
            new.pop(k, None)
    return new, None


def gable_eaves(r: dict, B: float):
    """How far over the walls' top each eave of a rectangular gable stands
    (−y, +y — its underside at the walls' outer line): "eave2" (m) lifts
    the +y side (+) or the −y one (−) — a French house's section, the
    eaves 0.45 apart (Marec, 2026-11-02). Kept so that the ridge stays
    inside the plan (at most 0.9 of the way to an eave)."""
    dh = float(r.get("eave2") or 0.0)
    if abs(dh) < 1e-9:
        return 0.0, 0.0
    t1 = math.tan(math.radians(float(r.get("slope", 30.0))))
    s2 = r.get("slope2")
    t2 = t1 if s2 is None else math.tan(math.radians(float(s2)))
    lo = -0.9 * B * (t1 + t2) - B * (t2 - t1)
    hi = 0.9 * B * (t1 + t2) - B * (t2 - t1)
    dh = min(max(dh, lo), hi)
    return max(0.0, -dh), max(0.0, dh)


def own_height(r: dict) -> bool:
    """The roof is at its own height, not on its level's walls."""
    return r.get("zmode") == "own"


def roof_base(r: dict, li: dict) -> float:
    """Where a roof's underside meets the walls' outer line: its level's
    wall tops (``li["under"]``), the level's floor + its own height, or ON
    BEAMS the top of the beams under its eaves (roofbeams, 09/12/2026)."""
    if own_height(r):
        return li["z0"] + float(r.get("zh", 2.50))
    if r.get("zmode") == "beams":
        return li["z0"] + float(r.get("zb", r.get("zh", 2.50)))
    if r.get("wtop") is not None:
        # ON WALLS OF THEIR OWN HEIGHT (12/12/2026): their top — still on
        # the walls, its gables and eave wedges filling them as ever
        return li["z0"] + float(r["wtop"])
    return li["under"]


def roof_faces(r: dict, base: float, wall_t: float = 0.20) -> list:
    """A roof's faces, resting on ``base`` (``roof_base``): a pitched
    roof's underside passes through the walls' outer top edge. At its own
    height it fills no wall under it (gable triangles, eave wedges): a
    lean-to on columns has none. ON BEAMS (roofbeams, 09/12/2026) the
    eave wedge is as wide as the beams, in timber, and its gable ends are
    open, boarded or glass."""
    beams = r.get("zmode") == "beams" and r.get("kind") != "canopy"
    faces = _roof_faces(r, base, wall_t)      # (on beams: as wide as they)
    if r.get("kind") == "canopy":
        return faces              # (R4: no openings, gutters, sheets apart)
    if r.get("kind") == "tower":
        # a TOWER (T, 09/12/2026 — rooftower): its metal seams its own,
        # nothing cut through it; at its own height no wedge over a wall
        if own_height(r):
            faces = [f for f in faces if f.get("color") != GABLE_COLOR]
        if r.get("gtr") or r.get("dpa"):
            from . import roofdrain as RD
            faces = faces + RD.faces(r, base, wall_t)
        return faces
    if own_height(r) or (beams and r.get("kind") in ("gable", "hip")
                         and pitched_plan(r) != "rect"):
        # (an L / T / U on beams: open all round, as at its own height) —
        # but END walls asked for as «Wall» (a profile roof's, a glass
        # roof's: ``_end``) stay: #133, 14/12/2026
        faces = [f for f in faces if f.get("color") != GABLE_COLOR
                 or f.get("_end")
                 or r.get("kind") in ("flat", "hidden")]
    if r.get("cover") == "metal" or r.get("mslopes") or r.get("mribs"):
        # its METAL SHEETS (PLANO_TELHADOS_2 R3 lot 4, 06/12/2026 —
        # roofmetal.py): every slope, some (a mixed roof), real ribs
        from . import roofmetal as RM
        faces = RM.apply(r, faces, base, wall_t)
    if r.get("holes") or r.get("rwin") or r.get("chim") or r.get("dorm")             or r.get("sol"):
        # its OPENINGS, ROOF WINDOWS, CHIMNEYS (R5 lot 2), DORMERS (R5
        # lot 3) and SOLAR PANELS (R7) (PLANO_TELHADOS_2 R1, 05/12/2026 —
        # roofcut.py): cut through whatever it is made of, closed, filled
        from . import roofcut as RC
        faces = RC.apply(r, faces, base, wall_t)
    if r.get("gtr") or r.get("dpa"):
        # its GUTTERS and DOWNPIPES (PLANO_TELHADOS_2 R6, 05/12/2026 —
        # Badis #107; roofdrain.py): along its eaves, down to the ground
        from . import roofdrain as RD
        faces = faces + RD.faces(r, base, wall_t)
    if r.get("_tcut"):
        # a TOWER beside it (rooftower, 09/12/2026): cut at its round wall
        # — the house's roof and the tower's never through each other
        from . import rooftower as RT
        faces = RT.cut_out(faces, r["_tcut"])
    return faces


def roof_tops(doc: dict, elevations, ids: set | None = None) -> dict:
    """{wall id: top} — a LIGHT-FRAMED straight wall at a pitched roof's
    gable end takes the roof's underside as its own top (a gable, a slope:
    ``W.clean_top``), so its frame goes up to the roof — studs, plates
    along the slopes, insulation, its boards — and the roof leaves its
    solid gable fill off it (``_off_own_tops``). His wish, 2026-11-02:
    «what people will expect of these walls». Only where the underside
    along the wall is one or two straight runs; an eave wall (level under
    the roof) keeps the roof's wedge, as before. Nothing stored: worked
    out at each build from the roof as it is. ``ids``: these walls only
    (a wall dragged: it and the walls meeting it)."""
    from . import framing as FR
    from . import roof_l
    walls = doc.get("walls") or []
    framed = [w for w in walls if FR.frame_of(w) is not None
              and w.get("kind", "line") == "line" and not w.get("cw")
              and W.top_of(w) is None
              and w.get("height", "level") == "level"
              and (ids is None or w["id"] in ids)]
    if not framed:
        return {}
    # (a shed's side walls too: one slope along them — the showcase's
    # steel-frame room kept a solid triangle over them, 2026-11-03)
    roofs = [e for e in doc.get("structure") or []
             if e.get("type") == "roof"
             and e.get("kind") in ("gable", "hip", "shed")
             and not own_height(e) and e.get("zmode") != "beams"
             and why_not(e) is None]
    if not roofs:
        return {}
    from shapely.geometry import Point, Polygon
    info = levels_info(doc, elevations)
    out = {}
    for lid in {w["level"] for w in framed}:
        rs = [r for r in roofs if r["level"] == lid]
        if not rs or lid not in info:
            continue
        li = info[lid]
        z0 = li["z0"]
        mine = [w for w in walls if w["level"] == lid]
        wall_t = max((float(w["t"]) for w in mine), default=0.20)
        unders = []                  # (plan polygon, (nx, ny, nz, d))
        for r in rs:
            # (read solid: its underside is the same — the rafters of a
            # framed core would leave gaps)
            solid = {k: v for k, v in r.items()
                     if k not in ("layers", "frame", "_hide", "cover",
                                  "pcov", "mslopes", "mribs")}
            for f in roof_faces(solid, roof_base(r, li), wall_t):
                if roof_layer_of_color(f.get("color")) is None:
                    continue
                pl = W._plane_of(f["loop"])
                if pl is None or pl[0][2] > -0.2:    # not its underside
                    continue
                try:
                    poly = Polygon([(q[0], q[1]) for q in f["loop"]])
                    poly = poly.buffer(1e-6)
                    unders.append((poly, pl, poly.bounds, r))
                except Exception:  # noqa: BLE001 — a face less
                    continue
        if not unders:
            continue

        def under_z(x, y, near):
            zs = [(pl[1] - pl[0][0] * x - pl[0][1] * y) / pl[0][2]
                  for poly, pl, bx, _r in near
                  if bx[0] <= x <= bx[2] and bx[1] <= y <= bx[3]
                  and poly.contains(Point(x, y))]
            return min(zs) if zs else None
        for w in framed:
            if w["level"] != lid:
                continue
            seg = W.centre(w)
            L = seg.L
            (ax, ay), (bx_, by_) = seg.at(0.0), seg.at(1.0)
            # (the roof faces over its line's box only: 30 framed walls
            # under 10 roofs were 0.14 s — his corporate model)
            near = [u for u in unders
                    if u[2][0] <= max(ax, bx_) and min(ax, bx_) <= u[2][2]
                    and u[2][1] <= max(ay, by_) and min(ay, by_) <= u[2][3]]
            if not near:
                continue
            # under TRUSSES the ceiling is flat (their bottom chords): a
            # wall inside the house stops under it — only the gable END
            # (its outer face on the roof's edge) goes up (the showcase
            # house, 2026-11-03: a partition went up through the trusses)
            if all(_trussed(u[3]) for u in near) and not _on_roof_edge(
                    w, [u[3] for u in near]):
                continue
            n = max(8, int(L / 0.10))
            ss = [L * k / n for k in range(n + 1)]
            hs = []
            for sv in ss:
                x, y = seg.at(sv / L)
                z = under_z(x, y, near)
                if z is None:
                    break
                hs.append(z - roof_l.GAP - z0)
            if len(hs) != len(ss) or max(hs) - min(hs) < 0.05:
                continue                 # not under it / an eave wall
            # (its plan with the walls near it only: 104 walls planned at
            # each build were 42 ms — his corporate model)
            pcs = W.plan(_near(mine, w)).get(w["id"])
            if not pcs:
                continue
            top = _fit_top(ss, hs, L, W.clear_span(w, pcs))
            if top is not None:
                out[w["id"]] = top
    return out


def _trussed(r: dict) -> bool:
    """A roof on trusses (its ceiling flat under their bottom chords)."""
    from . import framing as FR
    fr = FR.clean_frame(r.get("frame"))
    return bool(fr) and fr.get("system") == "trusses"


def _on_roof_edge(w: dict, roofs: list) -> bool:
    """A straight wall's line along one of these roofs' plan edges (the
    walls' outer line — within its thickness): a gable end, not a wall
    inside the house."""
    seg = W.centre(w)
    t = float(w.get("t", 0.2))
    mid = seg.at(0.5)
    for r in roofs:
        cs = r.get("corners") or []
        for p, q in zip(cs, cs[1:] + cs[:1]):
            dx, dy = q[0] - p[0], q[1] - p[1]
            n = math.hypot(dx, dy)
            if n < 1e-9:
                continue
            # parallel, and the wall's middle within its thickness of it
            if abs(dx * seg.u[1] - dy * seg.u[0]) / n > 0.02:
                continue
            k = ((mid[0] - p[0]) * dx + (mid[1] - p[1]) * dy) / (n * n)
            off = abs((mid[0] - p[0]) * dy - (mid[1] - p[1]) * dx) / n
            if -0.05 <= k <= 1.05 and off <= t + 0.05:
                return True
    return False


def _near(walls: list, w: dict) -> list:
    """The walls that can meet ``w`` (by their boxes, a margin around):
    its plan with them is its plan with them all."""
    def box(x):
        if x.get("kind", "line") != "line":      # a curve: always (rare)
            return (-1e9, -1e9, 1e9, 1e9)
        pts = [x["a"], x["b"]]
        g = float(x.get("t", 0.2)) + 0.6
        return (min(q[0] for q in pts) - g, min(q[1] for q in pts) - g,
                max(q[0] for q in pts) + g, max(q[1] for q in pts) + g)
    a = box(w)
    out = []
    for x in walls:
        b = box(x)
        if b[0] <= a[2] and a[0] <= b[2] and b[1] <= a[3] and a[1] <= b[3]:
            out.append(x)
    return out


def _fit_top(ss: list, hs: list, L: float, span: tuple) -> dict | None:
    """The heights ``hs`` along a wall (at ``ss``) as a top (``W``'s):
    one straight run (a slope) or two meeting at a ridge (a gable) —
    None: neither, within 1 cm."""
    def line(i, j):
        k = (hs[j] - hs[i]) / (ss[j] - ss[i])
        return lambda s: hs[i] + k * (s - ss[i])
    n = len(ss) - 1
    sa, sb = span
    one = line(0, n)
    if all(abs(one(sv) - h) < 0.01 for sv, h in zip(ss, hs)):
        return dict(W.clean_top({"kind": "slope", "h0": one(sa),
                                 "h1": one(sb), "was": "level"}),
                    s0=sa, s1=sb)         # (where they hold: W._end_heights)
    left, right = line(0, 1), line(n - 1, n)
    kl = hs[1] - hs[0]
    kr = hs[n] - hs[n - 1]
    if kl <= 0 or kr >= 0:
        return None
    # the ridge: where the two runs meet
    a0, b0 = left(0.0), (hs[1] - hs[0]) / (ss[1] - ss[0])
    a1, b1 = right(0.0), (hs[n] - hs[n - 1]) / (ss[n] - ss[n - 1])
    sp = (a1 - a0) / (b0 - b1)
    if not sa < sp < sb:
        return None
    if not all(abs(min(left(sv), right(sv)) - h) < 0.01
               for sv, h in zip(ss, hs)):
        return None
    return dict(W.clean_top({"kind": "gable", "h0": left(sa),
                             "h1": right(sb), "hp": left(sp), "at": sp / L,
                             "was": "level"}), s0=sa, s1=sb)


_ROOF_TOPS: dict = {}       # (a build's inputs → its walls' roof tops)


def with_roof_tops(doc: dict, elevations,
                   wall_ids=None) -> dict:
    """The document as it is BUILT: its framed gable walls with the roof's
    underside as their top (``roof_tops``) — the same doc when none.
    ``wall_ids``: only these walls are built (``walls_live``) — their tops
    and their neighbours' (a corner between them) are read, no more."""
    walls = doc.get("walls") or []
    if not any(w.get("frame") for w in walls):
        return doc                       # (most files: nothing to read)
    ids = None
    if wall_ids is not None:
        by = {w["id"]: w for w in walls}
        ids = {x["id"] for i in wall_ids if i in by
               for x in _near([w for w in walls
                               if w["level"] == by[i]["level"]], by[i])}
    # (its slabs too: the floor above sets where the roof sits — a slab
    # added up there left the old tops, 2026-11-03)
    key = repr((doc.get("levels"), doc.get("project"), walls,
                [e for e in doc.get("structure") or []
                 if e.get("type") in ("roof", "slab")],
                None if ids is None else sorted(ids)))
    tops = _ROOF_TOPS.get(key)
    if tops is None:
        tops = roof_tops(doc, elevations, ids)
        if len(_ROOF_TOPS) > 8:
            _ROOF_TOPS.clear()
        _ROOF_TOPS[key] = tops
    if not tops:
        return doc
    return dict(doc, walls=[dict(w, top=dict(tops[w["id"]]), _roof_top=True)
                            if w["id"] in tops else w
                            for w in doc.get("walls") or []])


def _off_own_tops(faces: list, walls: list) -> list:
    """A pitched roof's gable fill (its triangles over the end walls) left
    out where the wall under it has its OWN top (a gable, a slope drawn
    on the wall): it is the wall's — twice, it would fight."""
    def over(f):
        loop = f["loop"]
        cx = sum(p[0] for p in loop) / len(loop)
        cy = sum(p[1] for p in loop) / len(loop)
        for w in walls:
            seg = W.drawn(w)
            v = (cx - seg.p0[0], cy - seg.p0[1])
            s = v[0] * seg.u[0] + v[1] * seg.u[1]
            c = abs(v[0] * seg.u[1] - v[1] * seg.u[0])
            if -0.05 <= s <= seg.L + 0.05 and c <= float(w["t"]) + 0.30:
                return True
        return False
    return [f for f in faces if f.get("color") != GABLE_COLOR or not over(f)]


def _roof_faces(r: dict, base: float, wall_t: float = 0.20) -> list:
    """A roof's faces as its kind builds them — ON BEAMS (roofbeams,
    09/12/2026) its fills as wide as the beams, and leaning on a wall a
    hip, a flat… cut at the wall's face (a gable, a shed, a butterfly stop
    there by themselves)."""
    if r.get("zmode") == "beams" and r.get("kind") != "canopy":
        wall_t = float(r.get("bw", 0.15))
    if r.get("ow"):
        from . import roofbeams as RB
        if RB.needs_cut(r):
            return RB.leaning(r, base, wall_t, _roof_faces_built)
    return _roof_faces_built(r, base, wall_t)


def _roof_faces_built(r: dict, base: float, wall_t: float = 0.20) -> list:
    kind = r.get("kind", "flat")
    if kind == "canopy":
        # a CANOPY, an awning, a pergola (PLANO_TELHADOS_2 R4, 07/12/2026
        # — canopy.py): off a wall's face or on its posts
        from . import canopy as CN
        return CN.faces(r, base)
    if r.get("cover") == "glass":
        # «Covering: Glass» (PLANO_TELHADOS_2 R2, 05/12/2026): the same
        # roof, glazing on its slopes (roofglass.py)
        from . import roofglass as RG
        if RG.glazed(r):
            return RG.faces(r, base, wall_t)
    if kind == "tower":
        # a TOWER's (PLANO_TELHADO_TORRE_VIGAS T, 09/12/2026 — rooftower):
        # cone, bell or dome, smooth or faceted, over a round room
        from . import rooftower as RT
        return RT.faces(r, base, wall_t)
    if kind == "profile":
        # a PROFILE roof (PLANO_TELHADOS_2 R3, 06/12/2026 — roofprofile.py):
        # its section swept along it, each slope its own covering
        from . import roofprofile as RPF
        return RPF.faces(r, base, wall_t)
    t = float(r.get("t", 0.20))
    o = float(r.get("overhang", 0.0))
    if kind == "flat":
        from shapely.geometry import Polygon
        from shapely.geometry.polygon import orient
        poly = Polygon(r["corners"])
        if o > 1e-6:
            poly = poly.buffer(o, join_style=2)
        poly = orient(poly, 1.0)
        outer = list(poly.exterior.coords)[:-1]
        ph, pt = float(r.get("parapet", 0.0)), float(r.get("pt", 0.15))
        inner = poly.buffer(-pt, join_style=2) if ph > 1e-6 else None
        ringed = inner is not None and inner.geom_type == "Polygon" \
            and inner.area > 0.1
        # glass (R2): the glazing inside the parapet, the parapet from
        # the roof's underside up
        glass = bool(r.get("_glass")) and ringed
        slab = list(orient(inner, 1.0).exterior.coords)[:-1] if glass \
            else outer
        faces = _faces(W.solid({"outer": slab, "holes": []}, base,
                               base + t), FLAT_COLOR)
        if ringed:                                   # the parapet: a ring
            hole = list(orient(inner, 1.0).exterior.coords)[:-1]
            ring = {"outer": outer, "holes": [list(reversed(hole))]}
            faces += _faces(W.solid(ring, base if glass else base + t,
                                    base + t + ph), GABLE_COLOR)
        return faces
    if kind in ("gable", "hip") and pitched_plan(r) != "rect":
        # an L (roof_l.py — his go 2026-10-16, Badis's permit); any other
        # plan: the straight skeleton (roof_any.py — lot 0.12.0)
        from . import roof_any, roof_l
        got = roof_l.faces(r, base, wall_t, ROOF_COLOR, GABLE_COLOR) \
            if pitched_plan(r) == "l" else \
            roof_any.faces(r, base, wall_t, ROOF_COLOR, GABLE_COLOR)
        if got:
            return got
    (cx, cy), u0, ha, v0, hb = rect_frame(r["corners"])
    # x along the ridge (the longer side; a gable may be asked the other
    # way), y across, z up — a right-handed frame
    along = ha >= hb
    if kind == "gable" and r.get("ridge", "long") == "short":
        along = not along
    ux, A, B = (u0, ha, hb) if along else (v0, hb, ha)
    if kind in ("shed", "hidden") and r.get("fall") == "left":
        ux = (-ux[0], -ux[1])        # turned half round: the low side swaps
    uy = (-ux[1], ux[0])
    ang = math.radians(float(r.get("slope", 30.0)))
    tan, dz = math.tan(ang), t / math.cos(ang)
    go = float(r.get("go", o))       # the gable ends' overhang
    # the sides AGAINST A WALL (a porch on beams leaning on the house —
    # roofbeams «ow»): no overhang there, no gable end, no eave wedge
    ag = set()
    if r.get("ow"):
        from . import roofbeams as RB
        ag = RB.against(r, (cx, cy), ux, uy, A, B)
    r = dict(r, _ag=ag) if ag else r

    def P(x, y, z):
        return (cx + ux[0] * x + uy[0] * y, cy + ux[1] * x + uy[1] * y, z)
    if kind == "hidden":
        return _hidden_roof(r, base, A, B, P)
    if kind == "shed":
        return _shed_roof(base, A, B, o, go, tan, dz, wall_t, P, r)
    if kind == "butterfly":
        return _butterfly_roof(base, A, B, o, go, tan, dz, wall_t, P, r)
    if kind == "mansard":
        return _mansard_roof(r, base, A, B, o, ang, t, P)
    if kind == "gable":
        # (its extents each side: the overhang, none against a wall)
        Y0, Y1 = B + (0.0 if "-y" in ag else o), B + (0.0 if "+y" in ag else o)
        X0, X1 = A + (0.0 if "-x" in ag else go), A + (0.0 if "+x" in ag
                                                        else go)
        # each side its own slope (slope2 — the same when none) and its
        # eave h1 / h2 over the walls' top (eave2 — both 0 when none): the
        # ridge at ym across
        t1, t2, ym = gable_ridge(r, B)
        h1, h2 = gable_eaves(r, B)
        d1, d2 = t / math.cos(math.atan(t1)), t / math.cos(math.atan(t2))

        def zb(y):
            return base + (h1 + (B + y) * t1 if y <= ym
                           else h2 + (B - y) * t2)
        # the top's ridge: where the two top planes (dz over each side)
        # meet — off ym when the sides' thicknesses differ
        yt = ym + (d2 - d1) / (t1 + t2)
        # counter-clockwise in (y, z): along the underside, up the eave,
        # back along the top
        section = [(-Y0, zb(-Y0)), (ym, zb(ym)), (Y1, zb(Y1)),
                   (Y1, zb(Y1) + d2),
                   (yt, zb(yt) + (d1 if yt <= ym else d2)),
                   (-Y0, zb(-Y0) + d1)]
        faces = _layered_sweep(r, [(-Y0, zb(-Y0)), (ym, zb(ym)),
                                   (Y1, zb(Y1))], -X0, X1, P, A, B, ym,
                               base=base, wall_t=wall_t) \
            if layered_roof(r) else _sweep(section, -X0, X1, P, ROOF_COLOR)
        gaps = _truss_gaps(r, A, wall_t)
        # the gable walls: a triangle on each end wall, as thick as it —
        # 2 mm under the roof and 1 mm off the wall's faces (no coplanar
        # faces), its foot 1 mm down into the wall; under a lifted eave
        # (eave2) it reaches the wall's outer line, up to the roof there
        d = 0.002
        tri = [(-(B - d / t1), base - 0.001)] if h1 < 1e-9 else \
            [(-B + 0.001, zb(-B + 0.001) - d), (-B + 0.001, base - 0.001)]
        tri += [(B - d / t2, base - 0.001)] if h2 < 1e-9 else \
            [(B - 0.001, base - 0.001), (B - 0.001, zb(B - 0.001) - d)]
        tri.append((ym, zb(ym) - d))
        faces += _end_walls(tri, A, wall_t, P, r)
        # the EAVE walls up to the roof's underside: it passes over their
        # outer top edge, so a wedge was left open over their thickness —
        # seen in the sections (a customer's report, 2026-10-13)
        blk = _block_color(r)
        for side in (+1, -1):
            if ("+y" if side > 0 else "-y") not in ag:
                faces += _eave_wedge(side, B, wall_t, base, zb, d, A, P,
                                     gaps, blk)
        return faces
    # a hip roof IN LAYERS — with rafters (roof_hip.py, fase 4d)
    if layered_roof(r):
        from . import framing as FR
        from . import roof_hip
        ls = roof_layers(r)
        k = t / (sum(float(L["t"]) for L in ls) or t)
        return roof_hip.faces(r, base, A, B, P, ls, k,
                              LV.indexes(ls, r.get("_hide")),
                              FR.clean_frame(r.get("frame")),
                              roof_layer_color, RAFTER_COLOR, FR.FILL_COLOR,
                              LV.STUDS, LV.FILL)
    # a hip roof: four planes of one slope, the ridge along x
    Ao, Bo = A + o, B + o
    ze, zr = base - o * tan, base + B * tan
    r1, r2 = (-(A - B), 0.0), ((A - B), 0.0)
    sw, se, ne, nw = (-Ao, -Bo), (Ao, -Bo), (Ao, Bo), (-Ao, Bo)
    eaves = (sw, se, ne, nw)
    faces = []
    for loop in ([sw, se, r2, r1], [se, ne, r2], [ne, nw, r1, r2],
                 [nw, sw, r1]):
        pts = []
        for q in loop:
            if all(math.dist(q, p) > 1e-9 for p in pts):
                pts.append(q)
        zt = [ze if q in eaves else zr for q in pts]
        faces.append({"loop": [P(q[0], q[1], z + dz)
                               for q, z in zip(pts, zt)], "holes": [],
                      "color": ROOF_COLOR})
        faces.append({"loop": [P(q[0], q[1], z) for q, z in
                               reversed(list(zip(pts, zt)))], "holes": [],
                      "color": ROOF_COLOR})
    for i in range(4):                           # the eaves' fascias
        p, q = eaves[i], eaves[(i + 1) % 4]
        faces.append({"loop": [P(p[0], p[1], ze), P(q[0], q[1], ze),
                               P(q[0], q[1], ze + dz), P(p[0], p[1], ze + dz)],
                      "holes": [], "color": ROOF_COLOR})
    return faces


def roof_count(doc: dict, elevations, r: dict) -> dict:
    """A roof built in layers' quantities (step 2b): {"layers": [(layer,
    m² — along its top)], and a framed core's "rafters" (n), "rafter_m",
    "ridge_m", "fill" (m³), "kind", "depth"} — {} when it is not built in
    layers."""
    if r.get("kind") == "tower":
        # a TOWER's (rooftower, 09/12/2026): its layers, radial rafters
        from .rooftower import layered as _tower_layered
        if not _tower_layered(r):
            return {}
    elif not layered_roof(r) or r.get("cover") == "glass":
        return {}                  # (a glass roof: roof_glass_count)
    li = levels_info(doc, elevations).get(r["level"])
    if li is None:
        return {}
    wall_t = max((float(w["t"]) for w in doc.get("walls") or []
                  if w["level"] == r["level"]), default=0.20)
    c: dict = {}
    roof_faces(dict(r, _count=c), roof_base(r, li), wall_t)
    return c


def roof_glass_count(doc: dict, elevations, r: dict) -> dict:
    """A GLASS roof's quantities (R2, 05/12/2026): {"area" (m², along its
    slopes), "glass", "panel" (m²), "bars_m" (m of glazing bar)} — {}
    when it is not glass."""
    from . import roofglass as RG
    from . import roofprofile as RPF
    prof = r.get("kind") == RPF.KIND and any(
        c != "solid" for c in r.get("pcov") or [])
    if not RG.glazed(r) and not prof:
        return {}
    li = levels_info(doc, elevations).get(r["level"])
    if li is None:
        return {}
    wall_t = max((float(w["t"]) for w in doc.get("walls") or []
                  if w["level"] == r["level"]), default=0.20)
    if prof:                     # a profile roof's glass slopes (R3)
        return RPF.count(r, roof_base(r, li), wall_t)
    return RG.count(r, roof_base(r, li), wall_t)


def roof_section_symbols(doc: dict, elevations, r: dict, q,
                         nrm) -> dict | None:
    """What a vertical SECTION through ``q`` (normal ``nrm`` in plan)
    shows of a roof's LIGHT-FRAMED core (PLANO_TELHADO_CAMADAS 2c), as
    framing.section_symbols — {"blank": [polygons (x, y, z)], "lines":
    [(a, b)]}: a rafter cut across outlined with its X (wood), cut along
    outlined; the insulation outlined with its zigzag. Only a cut square
    to the ridge or along it (an oblique one: its cut stays filled, as a
    curved wall's). None: nothing of it cut."""
    from . import framing as FR
    fr = FR.clean_frame(r.get("frame"))
    if fr is None or not layered_roof(r):
        return None
    li = levels_info(doc, elevations).get(r["level"])
    if li is None:
        return None
    wall_t = max((float(w["t"]) for w in doc.get("walls") or []
                  if w["level"] == r["level"]), default=0.20)
    parts: list = []
    roof_faces(dict(r, _parts=parts, _hide=[]), roof_base(r, li), wall_t)
    if not parts:
        return None
    from shapely.geometry import LineString, Polygon
    P = parts[0]["P"]
    o = P(0.0, 0.0, 0.0)
    ex = [a - b for a, b in zip(P(1.0, 0.0, 0.0), o)]
    ey = [a - b for a, b in zip(P(0.0, 1.0, 0.0), o)]
    nx = nrm[0] * ex[0] + nrm[1] * ex[1]
    ny = nrm[0] * ey[0] + nrm[1] * ey[1]
    qx = (q[0] - o[0]) * ex[0] + (q[1] - o[1]) * ex[1]
    qy = (q[0] - o[0]) * ey[0] + (q[1] - o[1]) * ey[1]
    if abs(nx) > 0.999:
        across = False                    # square to the ridge: along them
    elif abs(ny) > 0.999:
        across = True                     # along the ridge: across them
    else:
        return None
    blank, lines = [], []

    # what is cut OUT of the roof (TELHADOS 2 «2D-2»): its openings and
    # skylights, roof windows, chimneys, dormers — no rafter nor
    # insulation drawn across their void; in the section's own plan (u, v)
    voids = None
    try:
        from shapely.ops import unary_union
        from . import roofcut as RC
        from . import roofdormer as DM
        from . import roofplanes as RP
        planes = RP.roof_planes(r, roof_base(r, li), wall_t)
        world = list(RC._hole_polys(r)) + DM.footprints(r, planes)
        if world:
            def loc(X, Y):
                return ((X - o[0]) * ex[0] + (Y - o[1]) * ex[1],
                        (X - o[0]) * ey[0] + (Y - o[1]) * ey[1])
            voids = unary_union([Polygon([loc(*c) for c in
                                          list(g.exterior.coords)[:-1]])
                                 for g in world if not g.is_empty])
    except Exception:  # noqa: BLE001 — its openings unread: as before
        voids = None

    def kept(two, along_x: bool, at: float) -> list:
        """``two`` (a section polygon: (y, z) cut at x = at, or (x, z) cut
        at y = at) without the stretches over a void."""
        if voids is None or voids.is_empty:
            return [two]
        ln = LineString([(at, -1e4), (at, 1e4)] if along_x
                        else [(-1e4, at), (1e4, at)])
        hit = ln.intersection(voids)
        ivs = []
        for seg in getattr(hit, "geoms", [hit]):
            if seg.geom_type == "LineString" and seg.length > 1e-4:
                cs = [c[1] if along_x else c[0] for c in seg.coords]
                ivs.append((min(cs), max(cs)))
        if not ivs:
            return [two]
        from shapely.geometry import box as sbox
        g = Polygon(two)
        for a, b in ivs:
            g = g.difference(sbox(a, -1e4, b, 1e4))
        return [list(p.exterior.coords)[:-1] for p in getattr(
            g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-7]

    def ring(poly):
        return list(zip(poly, poly[1:] + poly[:1]))

    def zigzag(poly2):
        """The insulation's zigzag inside a polygon (u, v): across its
        narrow side, along its long one, clipped to it."""
        g = Polygon(poly2)
        rect = list(g.minimum_rotated_rectangle.exterior.coords)[:4]
        e0 = (rect[1][0] - rect[0][0], rect[1][1] - rect[0][1])
        e1 = (rect[2][0] - rect[1][0], rect[2][1] - rect[1][1])
        a0, a1 = math.hypot(*e0), math.hypot(*e1)
        if min(a0, a1) < 1e-4:
            return []
        (L, u, d, v, c) = (a0, e0, a1, e1, rect[0]) if a0 >= a1 else \
            (a1, e1, a0, (-e0[0], -e0[1]), rect[1])
        u = (u[0] / L, u[1] / L)
        v = (v[0] / d, v[1] / d)
        k = max(2, math.ceil(L / (d / 2)))
        h, e = L / k, d * 0.12
        pts = [(c[0] + u[0] * j * h + v[0] * s, c[1] + u[1] * j * h
                + v[1] * s)
               for j, s in ((j, e if j % 2 == 0 else d - e)
                            for j in range(k + 1))]
        got = LineString(pts).intersection(g)
        out = []
        for ln in getattr(got, "geoms", [got]):
            if ln.geom_type == "LineString":
                cs = list(ln.coords)
                out += list(zip(cs, cs[1:]))
        return out

    for p in parts:
        if across:
            ys = [y for y, _z in p["sec"]]
            if not min(ys) + 1e-9 < qy < max(ys) - 1e-9:
                continue
            cut = Polygon(p["sec"]).intersection(
                LineString([(qy, -1e4), (qy, 1e4)]))
            for seg in getattr(cut, "geoms", [cut]):
                if seg.geom_type != "LineString":
                    continue
                zs = [c[1] for c in seg.coords]
                za, zb_ = min(zs), max(zs)
                if zb_ - za < 1e-4:
                    continue
                whole = [(p["xa"], za), (p["xb"], za), (p["xb"], zb_),
                         (p["xa"], zb_)]
                for two in kept(whole, False, qy):
                    blank.append([(x, qy, z) for x, z in two])
                    lines_2 = ring(two)
                    if p["what"] == "fill":
                        lines_2 += zigzag(two)
                    elif fr["kind"] == "wood" and p["xb"] - p["xa"] < 0.5 \
                            and len(two) == 4:
                        lines_2 += [(two[0], two[2]), (two[1], two[3])]
                    lines += [((a[0], qy, a[1]), (b[0], qy, b[1]))
                              for a, b in lines_2]
        else:
            if not p["xa"] + 1e-9 < qx < p["xb"] - 1e-9:
                continue
            for two in kept(list(p["sec"]), True, qx):
                blank.append([(qx, y, z) for y, z in two])
                lines_2 = ring(two) + (zigzag(two) if p["what"] == "fill"
                                       else [])
                lines += [((qx, a[0], a[1]), (qx, b[0], b[1]))
                          for a, b in lines_2]
    if not blank:
        return None
    return {"blank": [[P(*c) for c in poly] for poly in blank],
            "lines": [(P(*a), P(*b)) for a, b in lines]}


def _offset_line(under: list, h: float) -> list:
    """The roof's underside ``under`` [(y, z)] (eave → ridge / valley →
    eave, straight runs) lifted ``h`` square to it: each run h / cos
    higher, meeting where they cross; plumb at both eaves."""
    runs = []
    for (y0, z0), (y1, z1) in zip(under, under[1:]):
        k = (z1 - z0) / (y1 - y0)
        runs.append((y0, z0 + h * math.sqrt(1.0 + k * k), k))
    pts = [(under[0][0], runs[0][1])]
    for (ya, ca, ka), (yb, cb, kb) in zip(runs, runs[1:]):
        y = yb if abs(ka - kb) < 1e-9 else \
            (cb - ca + ka * ya - kb * yb) / (ka - kb)
        pts.append((y, ca + ka * (y - ya)))
    yl, cl, kl = runs[-1]
    pts.append((under[-1][0], cl + kl * (under[-1][0] - yl)))
    return pts


def _layered_sweep(r: dict, under: list, x0: float, x1: float, P,
                   A: float = 0.0, B: float = 0.0,
                   ridge: float | None = None, base: float | None = None,
                   wall_t: float = 0.20) -> list:
    """A LAYERED roof's slab (``roof_layers``, top → bottom — his OK
    2026-11-02): each layer its own band over the underside ``under``
    (``_offset_line``), swept x0 → x1, coloured as its layer
    (``roof_layer_color``). Where two layers meet ONE face stays — the
    lower one's top. Its layers hidden in the 3D (``_hide``, layerview):
    not built; the one over a hidden one keeps its underside.

    A LIGHT-FRAMED core (``frame`` — step 2b): rafters and insulation in
    place of the band (``_rafters``; A, B: the walls' outer lines, half
    along / across; ``ridge``: a gable's, across). ``r["_count"]`` (a
    dict, when given): its quantities written into it."""
    from . import framing as FR
    ls = roof_layers(r)
    t = float(r.get("t", 0.20))
    k = t / (sum(float(L["t"]) for L in ls) or t)
    hid = LV.indexes(ls, r.get("_hide"))
    fr = FR.clean_frame(r.get("frame"))
    core = next(i for i, L in enumerate(ls) if L["role"] == "core")
    n = len(ls)
    cnt = r.get("_count") if isinstance(r.get("_count"), dict) else None
    if base is not None and truss_xs(r, A, wall_t) is not None:
        return _truss_roof(r, ls, k, hid, fr, core, under, x0, x1, P, A, B,
                           base, wall_t, cnt)
    out, h = [], t
    for i, L in enumerate(ls):
        lo = 0.0 if i == n - 1 else h - float(L["t"]) * k
        bot, top = _offset_line(under, lo), _offset_line(under, h)
        if cnt is not None:
            cnt.setdefault("layers", []).append(
                (L, _run(top) * (x1 - x0)))
        if i == core and fr is not None:
            out += _rafters(r, fr, bot, top, x0, x1, P, A, B, ridge,
                            RAFTER_COLOR,
                            above=i > 0 and i - 1 not in hid,
                            below=i < n - 1 and i + 1 not in hid, cnt=cnt)
        elif i not in hid:
            # (its underside: the next one's top — not on a framed core,
            # whose rafters and insulation leave it open between them)
            nxt = i + 1
            skip = range(len(bot) - 1) if nxt < n and nxt not in hid \
                and not (nxt == core and fr is not None) else ()
            out += _sweep(bot + top[::-1], x0, x1, P, roof_layer_color(i),
                          skip)
        h = lo
    if fr is not None and core == n - 1:
        out += _soffit(under, B, x0, x1, P, cnt)
    return out


def _fascia_cut(band, y0: float, y1: float, zlo: float, zhi: float):
    """(the FASCIA boards — a framed core's ends at both eaves, FASCIA_T
    across —, the core cut back 1 mm off them)."""
    from shapely.geometry import box
    f = band.intersection(box(y0, zlo, y0 + FASCIA_T, zhi)).union(
        band.intersection(box(y1 - FASCIA_T, zlo, y1, zhi)))
    return f, band.intersection(box(y0 + FASCIA_T + 0.001, zlo,
                                    y1 - FASCIA_T - 0.001, zhi))


def _soffit(under: list, B: float, x0: float, x1: float, P,
            cnt=None) -> list:
    """The SOFFIT under each eave's overhang (a framed roof — his
    question, 2026-11-02): a board along the underside, 1 mm under it,
    from the fascia to the walls' outer face — none where there is no
    overhang."""
    from shapely.geometry import Polygon, box
    from shapely.geometry.polygon import orient
    lo = _offset_line(under, -0.001 - SOFFIT_T)
    hi = _offset_line(under, -0.001)
    band = Polygon(lo + hi[::-1]).buffer(0)
    zlo = min(z for _y, z in lo) - 1.0
    zhi = max(z for _y, z in hi) + 1.0
    out, area = [], 0.0
    y0, y1 = under[0][0], under[-1][0]
    for a, b in ((y0, -B - 0.001), (B + 0.001, y1)):
        if b - a < FASCIA_T + 0.01:
            continue                     # (no overhang there)
        g = band.intersection(box(a, zlo, b, zhi))
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 1e-8:
                sec = [tuple(c) for c in
                       list(orient(q, 1.0).exterior.coords)[:-1]]
                out += _sweep(sec, x0, x1, P, BLOCK_COLOR)
                area += q.area / SOFFIT_T * (x1 - x0)
    if cnt is not None:
        cnt["soffit_m2"] = cnt.get("soffit_m2", 0.0) + area
    return out


def truss_xs(r: dict, A: float, wall_t: float) -> list | None:
    """A TRUSSED roof's trusses (PLANO_TELHADO_ASNAS D4): their starts
    along the ridge, at the spacing, between the gable walls' inner faces
    (the framed gable walls are its gable-end trusses) — None: not a
    trussed roof (rafters, solid, a butterfly: rafters)."""
    from . import framing as FR
    fr = FR.clean_frame(r.get("frame"))
    if fr is None or fr.get("system") != "trusses" or \
            r.get("kind") not in ("gable", "shed") or not layered_roof(r):
        return None
    w = fr["w"]
    xs, _n = rafter_xs(A, A, fr)
    return [c for c in xs if c > -A + wall_t + 0.001
            and c + w < A - wall_t - 0.001]


def _truss_gaps(r: dict, A: float, wall_t: float) -> list | None:
    """[(x0, x1)] between the gable walls' inner faces, 1 mm off each
    truss — where the eave walls' tops are filled up to the roof (the
    blocking); None: no trusses (all the way)."""
    xs = truss_xs(r, A, wall_t)
    if xs is None:
        return None
    from . import framing as FR
    w = FR.clean_frame(r.get("frame"))["w"]
    out, a = [], -A + wall_t
    for c in xs:
        if c - 0.001 > a + 1e-4:
            out.append((a, c - 0.001))
        a = c + w + 0.001
    if A - wall_t > a + 1e-4:
        out.append((a, A - wall_t))
    return out


def _z_on(line: list, y: float) -> float:
    """The z of a section line [(y, z)] (y rising) at ``y`` — straight on
    past its ends."""
    for (ya, za), (yb, zb) in zip(line, line[1:]):
        if y <= yb or (yb, zb) == line[-1]:
            return za + (zb - za) * (y - ya) / ((yb - ya) or 1e-12)
    return line[-1][1]


def _truss_webs(fr: dict, mid: list, zc: float, B: float, dc: float,
                shed: bool) -> tuple:
    """A truss's webs (PLANO_TELHADO_ASNAS D2) as (a, b) centre lines
    (y, z), its shape: the chords' centre lines ``mid`` (the top) and z
    ``zc`` (the bottom), the walls' outer faces ±``B``. A lifted heel (an
    eave over the walls' top): a post at the wall. A shed's (mono): a post
    at its high wall, verticals and diagonals."""
    def top(y):
        return (y, _z_on(mid, y))

    def bot(y):
        return (y, zc)

    def lerp(a, b, f):
        return a + (b - a) * f
    webs = []

    def heel(side):
        """(the top node, the bottom node) at a heel — one point unless
        the eave is lifted (then a post at the wall)."""
        yw = side * (B - dc / 2)
        if _z_on(mid, side * B) - dc / 2 > zc + dc / 2:   # lifted
            webs.append((top(yw), bot(yw)))
            return top(yw), bot(yw)
        # where the top chord's centre line meets the bottom one's
        (ya, za), (yb, zb) = (mid[0], mid[1]) if side < 0 else \
            (mid[-2], mid[-1])
        y = ya + (zc - za) * (yb - ya) / ((zb - za) or 1e-12)
        return (y, zc), (y, zc)
    tl, bl = heel(-1)
    if shed:
        yh = B - dc / 2
        th, bh = top(yh), bot(yh)
        webs.append((th, bh))                     # the high post
        span = yh - bl[0]
        n = 2 if span <= 4.0 else 3 if span <= 7.0 else 4
        ts = [top(lerp(tl[0], yh, i / n)) for i in range(n + 1)]
        bs = [bot(lerp(bl[0], yh, i / n)) for i in range(n + 1)]
        for i in range(1, n):
            webs.append((ts[i], bs[i]))
            webs.append((ts[i], bs[i + 1]))
        return webs, "mono"
    tr, br = heel(+1)
    ap = max(mid, key=lambda p: p[1])
    from .framing import truss_pattern
    pat = truss_pattern(fr, 2 * B)

    def tL(f):
        return top(lerp(tl[0], ap[0], f))

    def tR(f):
        return top(lerp(tr[0], ap[0], f))

    def bA(f):
        return bot(lerp(bl[0], br[0], f))
    if pat == "kingpost":
        c = bot(ap[0])
        webs += [(ap, c), (c, tL(0.5)), (c, tR(0.5))]
    elif pat == "fink":
        b1, b2 = bA(1 / 3), bA(2 / 3)
        webs += [(tL(0.5), b1), (b1, ap), (ap, b2), (b2, tR(0.5))]
    elif pat == "doublefink":
        b = [bA(i / 5) for i in range(1, 5)]
        webs += [(tL(1 / 3), b[0]), (b[0], tL(2 / 3)), (tL(2 / 3), b[1]),
                 (b[1], ap), (ap, b[2]), (b[2], tR(2 / 3)),
                 (tR(2 / 3), b[3]), (b[3], tR(1 / 3))]
    else:                                         # howe
        h = 2 if 2 * B <= 8.0 else 3              # panels a side
        webs.append((ap, bot(ap[0])))
        for t0, b0 in ((tl, bl), (tr, br)):
            ys = [lerp(b0[0], ap[0], i / h) for i in range(h + 1)]
            for i in range(1, h):
                webs.append((top(ys[i]), bot(ys[i])))
            for i in range(1, h):
                webs.append((top(ys[i]), bot(ys[i + 1])))
    return webs, pat


def _no_holes(g) -> tuple:
    """A polygon with holes (a truss: the openings between its webs) cut
    across at each hole's corners into pieces with none — (the pieces, the
    cuts' ys: their faces there are inside the truss)."""
    from shapely.geometry import box
    ys = sorted({round(c[0], 9) for q in getattr(g, "geoms", [g])
                 for ring in q.interiors for c in ring.coords})
    if not ys:
        return [g], []
    x0, z0, x1, z1 = g.bounds
    cuts = [x0 - 1.0] + ys + [x1 + 1.0]
    return [g.intersection(box(a, z0 - 1.0, b, z1 + 1.0))
            for a, b in zip(cuts, cuts[1:])], ys


def _truss_roof(r: dict, ls: list, k: float, hid: set, fr: dict, core: int,
                under: list, x0: float, x1: float, P, A: float, B: float,
                base: float, wall_t: float, cnt) -> list:
    """A roof on TRUSSES (PLANO_TELHADO_ASNAS, his OK 2026-11-02): the
    layers down to the core on the slope (the core: the trusses' top
    chords), each truss a top chord, a bottom chord on the walls' top
    and its webs (``_truss_webs``) — one polygon, swept as thick as a
    truss; the layers under the core FLAT under the bottom chords (the
    ceiling, between the walls' inner faces) and the insulation on it
    between the bottom chords (a cold attic). Nothing on anything: the
    layer over the core keeps its underside, the insulation's ends are
    the trusses'. Eyes: «studs» (the trusses), «fill»."""
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    from . import framing as FR
    keys = set(r.get("_hide") or ())
    n = len(ls)
    w = fr["w"]
    out = []
    # the slope: the layers down to the core, on the underside
    h = sum(float(L["t"]) for L in ls[:core + 1]) * k
    dc = float(ls[core]["t"]) * k
    for i in range(core + 1):
        L = ls[i]
        lo = 0.0 if i == core else h - float(L["t"]) * k
        bot, top = _offset_line(under, lo), _offset_line(under, h)
        if cnt is not None:
            cnt.setdefault("layers", []).append((L, _run(top) * (x1 - x0)))
        if i == core:
            core_bot, core_top = bot, top
        elif i not in hid:
            skip = range(len(bot) - 1) if i + 1 < core and \
                i + 1 not in hid else ()
            out += _sweep(bot + top[::-1], x0, x1, P, roof_layer_color(i),
                          skip)
        h = lo
    # the ceiling: flat, under the bottom chords, inside the walls
    yi0, yi1 = -B + wall_t + 0.001, B - wall_t - 0.001
    xi0, xi1 = -A + wall_t + 0.001, A - wall_t - 0.001
    zc = base - 0.001
    for i in range(core + 1, n):
        tt = float(ls[i]["t"]) * k
        if cnt is not None:
            cnt.setdefault("layers", []).append(
                (ls[i], max(0.0, yi1 - yi0) * max(0.0, xi1 - xi0)))
        if i not in hid and yi1 > yi0 and xi1 > xi0:
            sec = [(yi0, zc - tt), (yi1, zc - tt), (yi1, zc), (yi0, zc)]
            skip = {0} if i + 1 < n and i + 1 not in hid else ()
            out += _sweep(sec, xi0, xi1, P, roof_layer_color(i), skip)
        zc -= tt
    # one truss, in (y, z)
    band = Polygon(core_bot + core_top[::-1]).buffer(0)
    zlo, zhi = base - 1.0, max(z for _y, z in core_top) + 1.0
    fascia, band = _fascia_cut(band, core_bot[0][0], core_bot[-1][0], zlo,
                               zhi)
    keep = box(core_bot[0][0] + FASCIA_T + 0.001, zlo,
               core_bot[-1][0] - FASCIA_T - 0.001, zhi)
    mid = _offset_line(under, dc / 2)
    shed = r.get("kind") == "shed"
    webs, pat = _truss_webs(fr, mid, base + dc / 2, B, dc, shed)
    env = Polygon(core_top + [(core_top[-1][0], zlo),
                              (core_top[0][0], zlo)]).buffer(0) \
        .intersection(box(-B, base, B, zhi))
    members = [band, box(-B, base, B, base + dc)] + \
        [LineString([a, b]).buffer(dc / 2, cap_style=2).intersection(env)
         for a, b in webs if math.dist(a, b) > 1e-6]
    truss = unary_union(members).buffer(0).intersection(keep)
    pieces, cuts = _no_holes(truss)
    above = core > 0 and core - 1 not in hid
    top_ln = LineString(core_top)

    def sections(g):
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 1e-8:
                yield [tuple(c) for c in
                       list(orient(q, 1.0).exterior.coords)[:-1]]

    def skips(sec, inside_cuts=True):
        out_, m = set(), len(sec)
        for e in range(m):
            p, q = sec[e], sec[(e + 1) % m]
            if inside_cuts and any(abs(p[0] - c) < 1e-7 and
                                   abs(q[0] - c) < 1e-7 for c in cuts):
                out_.add(e)          # (inside the truss: a cut of ours)
            elif above:
                mp = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                if all(top_ln.distance(Point(v)) < 1e-7 for v in (p, q, mp)):
                    out_.add(e)      # (the layer over it: its face)
        return out_
    secs = [s for g in pieces for s in sections(g)]
    for sec in sections(fascia):                  # the fascia boards
        out += _sweep(sec, x0, x1, P, BLOCK_COLOR, skips(sec, False))
    out += _soffit(under, B, x0, x1, P, cnt)
    xs = truss_xs(r, A, wall_t)
    full, _n = rafter_xs(A, x1, fr)
    barge = [c for c in full if c < -A - 1e-9 or c > A - w + 1e-9]
    parts = r.get("_parts") if isinstance(r.get("_parts"), list) else None
    if LV.STUDS not in keys:
        for c in xs:
            for sec in secs:
                out += _sweep(sec, c, c + w, P, RAFTER_COLOR, skips(sec))
        for c in barge:                           # the barge rafters
            for sec in sections(band):
                out += _sweep(sec, c, c + w, P, RAFTER_COLOR,
                              skips(sec, False))
    if parts is not None:
        for c in xs:
            for sec in sections(truss):
                parts.append({"what": "rafter", "sec": sec, "xa": c,
                              "xb": c + w, "P": P})
        for c in barge:
            for sec in sections(band):
                parts.append({"what": "rafter", "sec": sec, "xa": c,
                              "xb": c + w, "P": P})
    # the insulation on the ceiling, between the bottom chords
    fill = None
    if fr["fill"] == "insulation" and yi1 > yi0:
        fill = box(yi0, base, yi1, base + dc).difference(band)
        edges = [xi0] + [v for c in xs for v in (c, c + w)] + [xi1]
        spans = [(a, b) for a, b in zip(edges[::2], edges[1::2])
                 if b - a > 1e-4]
        if LV.FILL not in keys:
            studs = LV.STUDS not in keys
            for a, b in spans:
                for sec in sections(fill):
                    got = _sweep(sec, a, b, P, FR.FILL_COLOR)
                    if studs:            # (its ends: the trusses' faces)
                        got = [got[i] for i in range(len(got))
                               if not (i == 0 and b < xi1 - 1e-9)
                               and not (i == 1 and a > xi0 + 1e-9)]
                    out += got
        if parts is not None:
            for a, b in spans:
                for sec in sections(fill):
                    parts.append({"what": "fill", "sec": sec, "xa": a,
                                  "xb": b, "P": P})
    if cnt is not None:
        cnt["trusses"] = len(xs)
        cnt["pattern"] = pat
        cnt["span"] = 2 * B
        cnt["top_m"] = len(xs) * _run(mid)
        cnt["bottom_m"] = len(xs) * 2 * B
        cnt["web_m"] = len(xs) * sum(math.dist(a, b) for a, b in webs)
        cnt["barge"] = len(barge)
        cnt["barge_m"] = len(barge) * _run(mid)
        cnt["fill"] = (fill.area * sum(b - a for a, b in spans)
                       if fill is not None else 0.0)
        cnt["kind"] = fr["kind"]
        cnt["depth"] = dc
        cnt["fascia_m"] = 2 * (x1 - x0)
    return out


def _run(line: list) -> float:
    """A section line's length (y, z)."""
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def rafter_xs(A: float, X: float, fr: dict) -> tuple:
    """(the rafters' starts along the ridge — over the walls from one
    gable wall's outer face to the other's, at the spacing, the last one
    flush with the far face; a barge rafter at each end of an overhang
    wider than two of them —, how many are over the walls)."""
    w, sp = fr["w"], fr["s"]
    xs, c = [], -A
    while c < A - w - 0.005:
        xs.append(c)
        c += sp
    if not xs or xs[-1] < A - w - 1e-9:
        xs.append(A - w)
    inner = len(xs)
    if X - A > 2 * w + 0.005:                     # the gable overhang
        xs = [-X] + xs + [X - w]
    return xs, inner


def _rafters(r: dict, fr: dict, bot: list, top: list, x0: float, x1: float,
             P, A: float, B: float, ridge, color, above: bool, below: bool,
             cnt=None) -> list:
    """A roof's LIGHT-FRAMED core (step 2b, his OK 2026-11-02): rafters
    from the eaves up (their tails out over the eaves), at the spacing
    along the ridge (``rafter_xs``), a ridge board where they meet (a
    gable), and insulation between them inside the walls' outer lines
    (``fr["fill"]``) — none of them inside another, no two faces on each
    other: what lies on the layer over / under it (``above`` / ``below``)
    is that layer's face, a rafter's end against the ridge board the
    board's, the insulation's ends against the rafters theirs. Eyes:
    «studs» (the rafters, the ridge board) / «fill» (layerview)."""
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.geometry.polygon import orient
    from . import framing as FR
    keys = set(r.get("_hide") or ())
    band = Polygon(bot + top[::-1]).buffer(0)
    w = fr["w"]
    zlo = min(z for _y, z in bot) - 1.0
    zhi = max(z for _y, z in top) + 1.0
    depth = band.area / max(_run(bot), 1e-9)
    # the FASCIA at each eave: the core's end, the rafters 1 mm short of it
    fascia, band = _fascia_cut(band, bot[0][0], bot[-1][0], zlo, zhi)
    strip = box(ridge - w / 2, zlo, ridge + w / 2, zhi) \
        if ridge is not None else None
    lines = ([LineString(top)] if above else []) + \
        ([LineString(bot)] if below else [])
    walls_y = (ridge - w / 2, ridge + w / 2) if strip is not None else ()

    def on(q, line) -> bool:
        return line.distance(Point(q)) < 1e-7

    def sections(g):
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 1e-8:
                yield [tuple(c) for c in
                       list(orient(q, 1.0).exterior.coords)[:-1]]

    def faces(sec, xa, xb, col, caps=True, ends=False):
        skip = set()
        m = len(sec)
        for e in range(m):
            p, q = sec[e], sec[(e + 1) % m]
            mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            if any(on(p, ln) and on(q, ln) and on(mid, ln) for ln in lines):
                skip.add(e)
            elif ends and any(abs(p[0] - y) < 1e-7 and abs(q[0] - y) < 1e-7
                              for y in walls_y):
                skip.add(e)              # against the ridge board
        got = _sweep(sec, xa, xb, P, col, skip)
        return got if caps else got[2:]

    xs, inner = rafter_xs(A, x1, fr)
    raf = band.difference(strip) if strip is not None else band
    out = []
    for sec in sections(fascia):
        out += faces(sec, x0, x1, BLOCK_COLOR)
    # (``r["_parts"]``, a list when given: each solid as {"what": "rafter"
    # / "fill", "sec": [(y, z)], "xa", "xb", "P"} — the sections' X, 2c)
    parts = r.get("_parts") if isinstance(r.get("_parts"), list) else None
    if parts is not None:
        for c in xs:
            for sec in sections(raf):
                parts.append({"what": "rafter", "sec": sec, "xa": c,
                              "xb": c + w, "P": P})
        if strip is not None:
            for sec in sections(band.intersection(strip)):
                parts.append({"what": "rafter", "sec": sec, "xa": x0,
                              "xb": x1, "P": P})
        if fr["fill"] == "insulation":
            f = band.intersection(box(-B, zlo, B, zhi))
            if strip is not None:
                f = f.difference(strip)
            reg = xs[1:-1] if len(xs) > inner else xs
            for ca, cb in zip(reg, reg[1:]):
                if cb - (ca + w) >= 1e-4:
                    for sec in sections(f):
                        parts.append({"what": "fill", "sec": sec,
                                      "xa": ca + w, "xb": cb, "P": P})
    studs = LV.STUDS not in keys
    if studs:
        for c in xs:
            for sec in sections(raf):
                out += faces(sec, c, c + w, color, ends=True)
        if strip is not None:
            for sec in sections(band.intersection(strip)):
                out += faces(sec, x0, x1, color)
    fill = None
    if fr["fill"] == "insulation" and LV.FILL not in keys:
        fill = band.intersection(box(-B, zlo, B, zhi))
        if strip is not None:
            fill = fill.difference(strip)
        reg = xs[1:-1] if len(xs) > inner else xs   # (no barge rafters)
        for ca, cb in zip(reg, reg[1:]):
            if cb - (ca + w) < 1e-4:
                continue
            for sec in sections(fill):
                out += faces(sec, ca + w, cb, FR.FILL_COLOR, caps=not studs,
                             ends=True)
    if cnt is not None:
        # (each one along its top, eave to eave — a gable's: two, from the
        # eaves to the ridge board)
        per = len(list(sections(raf)))
        cnt["rafters"] = len(xs) * per
        cnt["rafter_m"] = len(xs) * (_run(top) - (w if strip is not None
                                                    else 0.0))
        cnt["ridge_m"] = (x1 - x0) if strip is not None else 0.0
        if fr["fill"] == "insulation":
            f = band.intersection(box(-B, zlo, B, zhi))
            if strip is not None:
                f = f.difference(strip)
            cnt["fill"] = f.area * max(0.0, 2 * A - inner * w)
        cnt["kind"] = fr["kind"]
        cnt["depth"] = depth
        cnt["fascia_m"] = 2 * (x1 - x0)
    return out


def _block_color(r: dict) -> tuple:
    """The eave walls' fill up to a roof: wood blocking under a framed
    roof (``BLOCK_COLOR``), the wall's own else — over BEAMS (a porch,
    roofbeams), timber blocking as a pergola's («Wood»)."""
    from .framing import clean_frame
    if (r or {}).get("zmode") == "beams":
        from .roofbeams import BOARD_COLOR
        return BOARD_COLOR
    return BLOCK_COLOR if layered_roof(r) and \
        clean_frame(r.get("frame")) is not None else GABLE_COLOR


def _end_mode(r: dict) -> str:
    """A rectangle roof's ends (and a shed's high wall, a butterfly's eave
    walls): "wall", "glass", "open" — a glass roof's «End walls» (R2) —
    or, ON BEAMS with no wall there, "open" / "boarded" / "glass"
    (roofbeams «gend», 09/12/2026)."""
    g = (r or {}).get("_glass")
    if g:
        return g.get("gend", "wall")
    if (r or {}).get("zmode") == "beams":
        from .roofbeams import gend
        return gend(r)
    return "wall"


def _end_glass() -> dict:
    """A solid roof's glazed ends' settings (on beams): the glass roof's
    defaults — a dark frame, clear glass."""
    from . import roofglass as RG
    return dict(RG.DEFAULTS, cover="glass")


def _glass_along(g, A, B, wall_t, base, ztop, P, side: int = +1) -> list:
    """GLASS along a roof's side, on its wall's / beam's middle, from its
    top up to ``ztop`` (a shed's high side, a butterfly's eave), its bars
    as the glass roof's: ``side`` +1 the +y side, −1 the other (turned
    half round, so its faces still look out)."""
    from shapely.geometry import box as _box
    from . import roofglass as RG
    xa, xb = -A + wall_t, A - wall_t
    if ztop <= base + 0.01 or xb <= xa:
        return []
    ym_ = side * (B - wall_t / 2)
    o0 = P(0.0, 0.0, 0.0)

    def Ph(s, c, z):
        return P(side * s, ym_ + side * c, z)

    def dh(ds, dz, dc):
        q = P(side * ds, side * dc, dz)
        return (q[0] - o0[0], q[1] - o0[1], q[2] - o0[2])
    wd = RG.wall_depth(g, wall_t)
    return RG.glaze(_box(xa, base - 0.001, xb, ztop), Ph, dh,
                    dict(g, gd=wd, gop="none", _pat=None), c0=-wd / 2)


def _boards_along(B, base, zb, d, A, wall_t, P, side: int = +1) -> list:
    """Timber BOARDS closing a roof's side over a beam (a shed's high side,
    a butterfly's eave — «Boarded» on beams): on the beam's outer half,
    from its top up to the roof's underside, between the ends."""
    from .roofbeams import BOARD_COLOR, BOARD_T
    yo = side * (B - 0.001)
    yi = side * (B - min(BOARD_T, wall_t - 0.002))
    lo, hi = (yi, yo) if side > 0 else (yo, yi)
    quad = [(lo, base - 0.001), (hi, base - 0.001), (hi, zb(hi) - d),
            (lo, zb(lo) - d)]
    return _sweep(quad, -A + 0.001, A - 0.001, P, BOARD_COLOR)


def _eave_wedge(side, B, wall_t, base, zb, d, A, P, gaps=None,
                color=GABLE_COLOR) -> list:
    """The eave wall's top filled up to the roof's underside (a wedge as
    thick as the wall, ``side`` +1 / −1 across), between the end walls —
    2 mm under the roof, 1 mm off the wall's faces, its foot 1 mm into the
    wall (nothing coplanar). ``gaps``: [(x0, x1)] — a trussed roof's, the
    blocking between its trusses (``_truss_gaps``)."""
    yo, yi = side * (B - 0.001), side * (B - wall_t + 0.001)
    if zb(yi) - d <= base + 0.002:
        return []                         # a slope too low to leave a gap
    zo = zb(yo) - d                       # a lifted eave (eave2): a quad
    tri = [(yi, base - 0.001), (yo, base - 0.001)] \
        + ([(yo, zo)] if zo > base + 0.002 else []) + [(yi, zb(yi) - d)]
    if side < 0:                          # counter-clockwise in (y, z)
        tri = [(yo, base - 0.001), (yi, base - 0.001), (yi, zb(yi) - d)] \
            + ([(yo, zo)] if zo > base + 0.002 else [])
    out = []
    for xa, xb in gaps or [(-A + wall_t, A - wall_t)]:
        out += _sweep(tri, xa, xb, P, color)
    return out


def _end_walls(poly, A, wall_t, P, r) -> list:
    """A rectangle roof's two END walls up to it (a gable's triangle, a
    shed's trapezoid, a butterfly's V), in (y, z), at x = ±A: the wall's
    fill — or, on a GLASS roof (R2, 05/12/2026), glass or nothing as its
    «Gable ends» say. ON BEAMS (roofbeams): open, boarded or glass — and
    none at an end against a wall (the house's own wall is there)."""
    ag = (r or {}).get("_ag") or set()
    mode = _end_mode(r)
    out = []
    for side in (+1, -1):
        if ("+x" if side > 0 else "-x") in ag or mode == "open":
            continue
        if mode == "wall":
            got = _sweep(poly, A - wall_t + 0.001, A - 0.001, P,
                         GABLE_COLOR) if side > 0 else \
                _sweep(poly, -A + 0.001, -A + wall_t - 0.001, P, GABLE_COLOR)
            if (r or {}).get("_glass"):
                # (a glass roof's «End walls: Wall», asked for: kept at its
                # own height too — #133, 14/12/2026; a solid roof's, as
                # ever, not)
                for f in got:
                    f["_end"] = True
            out += got
        elif mode == "boarded":
            from .roofbeams import BOARD_COLOR, BOARD_T
            bt = min(BOARD_T, wall_t - 0.002)
            out += _sweep(poly, A - bt, A - 0.001, P, BOARD_COLOR) \
                if side > 0 else \
                _sweep(poly, -A + 0.001, -A + bt, P, BOARD_COLOR)
        else:                                        # glass
            from . import roofglass as RG
            g = (r or {}).get("_glass") or _end_glass()
            out += RG.end_faces(poly, side * (A - wall_t / 2), P, g, wall_t)
    return out


def _shed_roof(base, A, B, o, go, tan, dz, wall_t, P, r=None) -> list:
    """One slope, low on −y: its underside passes through the low wall's
    outer top edge. The end walls rise to it (a trapezoid each) and the
    high wall goes up under it — 2 mm under the roof, 1 mm off the walls'
    faces (nothing coplanar). Against a wall (``_ag``, on beams): no
    overhang, no end wall, no high wall, no wedge on that side."""
    ag = (r or {}).get("_ag") or set()
    Y0, Y1 = B + (0.0 if "-y" in ag else o), B + (0.0 if "+y" in ag else o)
    X0, X1 = A + (0.0 if "-x" in ag else go), A + (0.0 if "+x" in ag else go)

    def zb(y):
        return base + (y + B) * tan
    faces = _layered_sweep(r, [(-Y0, zb(-Y0)), (Y1, zb(Y1))], -X0, X1, P,
                           A, B, base=base, wall_t=wall_t) \
        if r and layered_roof(r) else \
        _sweep([(-Y0, zb(-Y0)), (Y1, zb(Y1)), (Y1, zb(Y1) + dz),
                (-Y0, zb(-Y0) + dz)], -X0, X1, P, ROOF_COLOR)
    d = 0.002
    y0 = -B + 2 * d / tan                  # where the end wall starts
    y1 = B - 0.001
    trap = [(y0, base - 0.001), (y1, base - 0.001), (y1, zb(y1) - d),
            (y0, zb(y0) - d)]
    faces += _end_walls(trap, A, wall_t, P, r)
    # the high wall, between the end walls
    h0 = B - wall_t + 0.001
    high = [(h0, base - 0.001), (y1, base - 0.001), (y1, zb(y1) - d),
            (h0, zb(h0) - d)]
    gaps = _truss_gaps(r, A, wall_t) if r else None
    g = (r or {}).get("_glass")
    mode = _end_mode(r)
    if "+y" in ag:
        pass                               # the house's wall is its high wall
    elif mode == "boarded":
        faces += _boards_along(B, base, zb, d, A, wall_t, P)
    elif mode == "glass":
        # a glass roof's ends glass (R2): its high wall too — a clerestory
        # under the high eave (open: nothing)
        faces += _glass_along(g or _end_glass(), A, B, wall_t, base,
                              zb(y1) - d, P)
    elif mode == "wall":
        for xa, xb in gaps or [(-A + wall_t, A - wall_t)]:
            faces += _sweep(high, xa, xb, P, GABLE_COLOR)
    # the low wall up to the roof's underside (see _eave_wedge)
    if "-y" not in ag:
        faces += _eave_wedge(-1, B, wall_t, base, zb, d, A, P, gaps,
                             _block_color(r) if r else GABLE_COLOR)
    return faces


def _butterfly_roof(base, A, B, o, go, tan, dz, wall_t, P,
                    r=None) -> list:
    """A BUTTERFLY roof (0.15.0, B6): two slopes falling to a valley along
    the middle (x), its underside on the walls' top there, high at the
    eaves. The eave walls rise to it, the end walls get its V (two
    triangles) — 2 mm under the roof, 1 mm off the walls' faces. Against
    a wall (``_ag``, on beams): no overhang, no wall on that side."""
    ag = (r or {}).get("_ag") or set()
    Y0, Y1 = B + (0.0 if "-y" in ag else o), B + (0.0 if "+y" in ag else o)
    X0, X1 = A + (0.0 if "-x" in ag else go), A + (0.0 if "+x" in ag else go)

    def zb(y):
        return base + abs(y) * tan
    section = [(-Y0, zb(-Y0)), (0, zb(0)), (Y1, zb(Y1)), (Y1, zb(Y1) + dz),
               (0, zb(0) + dz), (-Y0, zb(-Y0) + dz)]
    faces = _layered_sweep(r, [(-Y0, zb(-Y0)), (0, zb(0)), (Y1, zb(Y1))],
                           -X0, X1, P, A, B) if r and layered_roof(r) else \
        _sweep(section, -X0, X1, P, ROOF_COLOR)
    d = 0.002
    b2 = B - 0.001
    for tri in ([(0.0, base - 0.001), (b2, base - 0.001), (b2, zb(b2) - d)],
                [(-b2, base - 0.001), (0.0, base - 0.001), (-b2, zb(-b2) - d)]):
        faces += _end_walls(tri, A, wall_t, P, r)
    # the eave walls up to its underside (high there), between the ends —
    # on beams as its ends say (open, boarded…), none against a wall
    mode = _end_mode(r)
    for side in (+1, -1):
        if ("+y" if side > 0 else "-y") in ag or (
                mode == "open" and (r or {}).get("zmode") == "beams"):
            continue                 # (a glass roof's eave walls: as ever)
        if mode == "boarded":
            faces += _boards_along(B, base, zb, d, A, wall_t, P, side)
            continue
        if mode == "glass" and (r or {}).get("zmode") == "beams":
            faces += _glass_along(_end_glass(), A, B, wall_t, base,
                                  zb(B - 0.001) - d, P, side)
            continue
        yo, yi = side * (B - 0.001), side * (B - wall_t + 0.001)
        lo, hi = (yi, yo) if side > 0 else (yo, yi)
        quad = [(lo, base - 0.001), (hi, base - 0.001), (hi, zb(hi) - d),
                (lo, zb(lo) - d)]
        faces += _sweep(quad, -A + wall_t, A - wall_t, P, GABLE_COLOR)
    return faces


#: a mansard's LOWER slope (the steep one) — the upper is the roof's slope
MANSARD_LOW = 70.0


def _mansard_roof(r, base, A, B, o, ang, t, P) -> list:
    """A MANSARD roof (0.15.0, B6): on every side a steep lower slope
    (``MANSARD_LOW``) rising ``mh`` (its «Break height») from the walls,
    then a hip roof of the roof's own slope over what is left. Its
    underside passes through the walls' outer top edge, as a hip's."""
    lo = math.radians(MANSARD_LOW)
    tl, tu = math.tan(lo), math.tan(ang)
    dl, du = t / math.cos(lo), t / math.cos(ang)
    mh = min(max(float(r.get("mh", 1.20)), 0.30), 6.0)
    inset = mh / tl
    a1, b1 = A - inset, B - inset
    if b1 < 0.3:                          # too narrow for an upper part
        a1, b1 = A - (B - 0.3), 0.3
        inset = B - 0.3
        mh = inset * tl
    Ao, Bo = A + o, B + o
    ze, zm = base - o * tl, base + mh             # eaves, the break
    zr = zm + b1 * tu                             # the ridge
    faces = []

    def panel(loop, zs, dz):
        faces.append({"loop": [P(q[0], q[1], z + dz)
                               for q, z in zip(loop, zs)], "holes": [],
                      "color": ROOF_COLOR})
        faces.append({"loop": [P(q[0], q[1], z) for q, z in
                               reversed(list(zip(loop, zs)))], "holes": [],
                      "color": ROOF_COLOR})
    # the lower ring: four trapezoids, eaves → break
    E = [(-Ao, -Bo), (Ao, -Bo), (Ao, Bo), (-Ao, Bo)]
    M = [(-a1, -b1), (a1, -b1), (a1, b1), (-a1, b1)]
    for i in range(4):
        j = (i + 1) % 4
        panel([E[i], E[j], M[j], M[i]], [ze, ze, zm, zm], dl)
    # the upper hip: its underside at the break where the lower one's top
    # is (no step on top)
    up = dl - du
    r1, r2 = (-(a1 - b1), 0.0), ((a1 - b1), 0.0)
    sw, se, ne, nw = M
    for loop in ([sw, se, r2, r1], [se, ne, r2], [ne, nw, r1, r2],
                 [nw, sw, r1]):
        pts = []
        for q in loop:
            if all(math.dist(q, p) > 1e-9 for p in pts):
                pts.append(q)
        zs = [zm + up if q in M else zr + up for q in pts]
        panel(pts, zs, du)
    for i in range(4):                            # the eaves' fascias
        p, q = E[i], E[(i + 1) % 4]
        faces.append({"loop": [P(p[0], p[1], ze), P(q[0], q[1], ze),
                               P(q[0], q[1], ze + dl), P(p[0], p[1], ze + dl)],
                      "holes": [], "color": ROOF_COLOR})
    return faces


def hidden_parts(r: dict, A: float, B: float) -> dict:
    """A hidden roof's measures, in its frame (x along, y across, from its
    centre; z over the walls' top): the room inside the parapet, the
    gutters' spans, the sheets' low and high edges, the ridge's top and
    the parapet's height."""
    t = float(r.get("t", 0.20))
    pt = float(r.get("pt", 0.15))
    gw = float(r.get("gutter", 0.30))
    two = int(r.get("slopes", 2)) == 2
    tan = math.tan(math.radians(float(r.get("slope", 10.0))))
    ai, bi = A - pt, B - pt                    # inside the parapet
    g0 = t + 0.001                             # the gutters' floor
    gutters = [(-bi + 0.001, -bi + 0.001 + gw)]
    if two:
        gutters.append((bi - 0.001 - gw, bi - 0.001))
    y_low = -bi + 0.001 + gw / 2               # over the gutter's middle
    z_low = g0 + GUTTER_DEPTH + 0.02           # over its lip
    run = (-y_low) if two else (bi - 0.01 - y_low)
    top = z_low + run * tan + SHEET_T / math.cos(math.atan(tan))
    ph = (top + PARAPET_CLEAR if r.get("pauto", True)
          else float(r.get("parapet", 1.0)))
    return {"ai": ai, "bi": bi, "t": t, "g0": g0, "gutters": gutters,
            "y_low": y_low, "z_low": z_low, "two": two, "tan": tan,
            "top": top, "ph": ph}


def hidden_height(r: dict) -> float:
    """A hidden roof's parapet height (over the walls' top), as built."""
    _c, _u, ha, _v, hb = rect_frame(r["corners"])
    A, B = (ha, hb) if ha >= hb else (hb, ha)
    return round(hidden_parts(r, A, B)["ph"], 2)


def _hidden_roof(r: dict, base: float, A: float, B: float, P) -> list:
    """A HIDDEN roof (telhado embutido): the walls go on up as a parapet;
    inside it, a slab, the gutter(s) on it along the low side(s), and one
    or two slopes of sheets falling into them — under the parapet's top
    («Auto»: its ridge + 10 cm). 1 mm between every two parts."""
    from . import walls as W
    m = hidden_parts(r, A, B)
    ai, bi, tan = m["ai"], m["bi"], m["tan"]

    def rect(a, b):
        return [P(x, y, 0)[:2] for x, y in ((-a, -b), (a, -b), (a, b),
                                             (-a, b))]
    faces = _faces(W.solid({"outer": rect(A, B),
                            "holes": [list(reversed(rect(ai, bi)))]},
                           base, base + m["ph"]), GABLE_COLOR)
    faces += _faces(W.solid({"outer": rect(ai - 0.001, bi - 0.001),
                             "holes": []}, base, base + m["t"]), FLAT_COLOR)
    e, gd, z0 = 0.02, GUTTER_DEPTH, base + m["g0"]
    for y0, y1 in m["gutters"]:                # a U, open on top
        u = [(y0, z0), (y1, z0), (y1, z0 + gd), (y1 - e, z0 + gd),
             (y1 - e, z0 + e), (y0 + e, z0 + e), (y0 + e, z0 + gd),
             (y0, z0 + gd)]
        faces += _sweep(u, -ai + 0.001, ai - 0.001, P, GUTTER_COLOR)
    dz = SHEET_T / math.cos(math.atan(tan))
    yl, zl = m["y_low"], base + m["z_low"]
    if m["two"]:
        def zb(y):
            return zl + (-yl - abs(y)) * tan
        sec = [(yl, zb(yl)), (0, zb(0)), (-yl, zb(-yl)), (-yl, zb(-yl) + dz),
               (0, zb(0) + dz), (yl, zb(yl) + dz)]
    else:
        yh = bi - 0.01

        def zb(y):
            return zl + (y - yl) * tan
        sec = [(yl, zb(yl)), (yh, zb(yh)), (yh, zb(yh) + dz),
               (yl, zb(yl) + dz)]
    faces += _sweep(sec, -ai + 0.01, ai - 0.01, P, SHEET_COLOR)
    return faces


def roof_outline(walls: list[dict], union, kind: str):
    """A roof's outline from its level's walls: their outer contour; a
    pitched roof's, the rectangle round it (turned with the building)."""
    loop = inside_walls(walls, union)
    return roof_corners(loop, kind) if loop else loop


def roof_corners(corners, kind: str) -> list:
    """A roof's corners as stored: a flat roof's as drawn; a pitched
    roof's, the rectangle round them (turned with them) — but a hip or
    gable one over an L at right angles keeps the L (roof_l.py), and over
    any other plan its outline (roof_any.py: T, U, oblique… — 0.12.0)."""
    if kind == "canopy":                 # (R4: its first side the wall's)
        from . import canopy as CN
        return [[round(p[0], 4), round(p[1], 4)] for p in CN.ccw(corners)]
    pts = _ccw([tuple(p) for p in corners])
    if kind == "tower":
        # (T: its round outline, as it is — any other, the circle round it)
        from . import rooftower as RT
        if len(pts) < 12:
            got = RT.round_of(pts)
            if got is not None:
                return RT.ring(*got)
        return [[round(p[0], 4), round(p[1], 4)] for p in pts]
    if kind in ("gable", "hip"):
        from . import roof_any, roof_l
        fr = roof_l.frame(pts)
        if fr is not None:
            o, u, v, loc = fr
            pts = [(o[0] + u[0] * x + v[0] * y, o[1] + u[1] * x + v[1] * y)
                   for x, y in loc]
            return [[round(p[0], 4), round(p[1], 4)] for p in pts]
        if roof_any.ok(pts):
            return [[round(p[0], 4), round(p[1], 4)]
                    for p in roof_any.clean_outline(pts)]
    if kind != "flat":
        from shapely.geometry import Polygon
        rect = Polygon(pts).minimum_rotated_rectangle
        pts = _ccw(list(rect.exterior.coords)[:-1])
    return [[round(p[0], 4), round(p[1], 4)] for p in pts]


# ---- everything, with its faces ----------------------------------------------------
#: a slab stops this far inside the outer face of the outside walls over it
#: (his rule, 2026-10-10: 1 mm still showed lines; 1 cm showed them from
#: afar too — the host draws edges with a depth offset: 3 cm, as railings'
#: BODY_IN)
SLAB_IN = 0.03


def outside_walls(mine: list[dict], plans: dict):
    """(ids, cutter, foot) of a level's OUTSIDE walls — those with a face
    on the outer contour of all its walls together — the 1 cm strip,
    inside that contour, under them: where a slab under them gives way —
    and that contour filled (``foot``; None without walls). Such a
    wall goes down through its level's slab (his ask, 2026-10-10: with the
    slab hidden a gap showed under it; in a real building no slab edge
    shows on the façade). Partitions stay on the slab."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = {}
    for wid, pcs in plans.items():
        for pc in pcs:
            try:
                p = Polygon(pc["outer"], pc.get("holes") or []).buffer(0)
            except Exception:  # noqa: BLE001
                continue
            if not p.is_empty:
                polys.setdefault(wid, []).append(p)
    if not polys:
        return set(), None, None
    union = unary_union([p for ps in polys.values() for p in ps])
    foot = unary_union([Polygon(g.exterior)
                        for g in getattr(union, "geoms", [union])])
    edge = foot.boundary.buffer(0.003)
    t = {w["id"]: float(w["t"]) for w in mine}

    def long(wid):
        # its own length (a short return: its whole face on the contour)
        try:
            return float(W.drawn(next(w for w in mine
                                      if w["id"] == wid)).L)
        except Exception:  # noqa: BLE001
            return 1e9
    on = {wid: sum(p.exterior.intersection(edge).length for p in ps)
          for wid, ps in polys.items()}
    # on the contour along more than a partition's end — or, a SHORT wall
    # (a return between two outside walls, Drazen #105, 2026-11-16: 200 mm
    # long, as long as it is thick), along its whole length
    ids = {wid for wid, L in on.items()
           if L > max(0.3, 2 * t.get(wid, 0.2))
           or (long(wid) <= 2 * t.get(wid, 0.2) + 1e-6
               and L >= 0.9 * long(wid) and L > t.get(wid, 0.2) * 0.5)}
    if not ids:
        return ids, None, foot
    strip = foot.difference(foot.buffer(-SLAB_IN, join_style=2))
    under = unary_union([p for wid in ids for p in polys[wid]]).buffer(0.002)
    cut = strip.intersection(under)
    # a CURTAIN wall: the slab runs into it up to 1 cm short of its band
    # (the band hides the slab's edge; stopped at its inner face, a dark
    # slot showed along the floor) — curtain.py
    by_id = {w["id"]: w for w in mine}
    extra = []
    for wid in ids:
        w = by_id.get(wid)
        if not w or not w.get("cw") or w.get("kind", "line") != "line":
            continue
        from shapely import affinity
        from shapely.geometry import Point, box as _bx
        from . import curtain
        seg = W.centre(w)
        nx, ny = -seg.u[1], seg.u[0]
        mx, my = seg.at(0.5)
        t = float(w["t"])
        out = 1.0 if not foot.contains(Point(mx + nx * (t / 2 + 0.02),
                                             my + ny * (t / 2 + 0.02))) \
            else -1.0
        # the band on the OUTER face (2026-10-14): the slab up to 1 cm
        # behind it
        k = t / 2 - (curtain.FACE + curtain.BAND_T + 0.01)
        c0, c1 = (k, t) if out > 0 else (-t, -k)
        g = _bx(-1e4, c0, 1e4, c1)
        g = affinity.rotate(g, math.degrees(math.atan2(seg.u[1], seg.u[0])),
                            origin=(0, 0))
        g = affinity.translate(g, seg.p0[0], seg.p0[1])
        extra.append(unary_union(polys[wid]).buffer(0.002).intersection(g))
    if extra:
        cut = unary_union([cut] + extra)
    return ids, cut.buffer(0), foot


def _depth_under(doc: dict, info: dict, lid: str):
    """p → how far under level ``lid``'s floor the excavation's floor is
    there (None: no pit under it) — for ``wall_drops``."""
    z0 = info[lid]["z0"]

    def depth(p):
        g = ground_under(doc, info, lid, p)
        return None if g is None else z0 - g
    return depth


def _has_below(info: dict, lid: str) -> bool:
    """Level ``lid`` has another level under it (never the lowest)."""
    z = info[lid]["z0"]
    return any(v["z0"] < z - 1e-6 for k, v in info.items() if k != lid)


def partitions_over(mine: list[dict], plans: dict, ids, opened,
                    slabs=(), below: bool = False) -> set:
    """The ids of the partitions (not ``ids``, the outside walls; no base
    of their own) standing over a place where their slab is open
    (``opened``: plan outlines) — or, on a level with one UNDER it
    (``below``), where no slab of theirs (``slabs``) is under them at all
    (his shaft, 2026-10-23: only the landings had slabs; the wall between
    the flights stood on air, 15 cm over the one below) — ``wall_drops``."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from .ramps import HOLE_CLEAR
    try:
        # (as the slab is cut: a flight's way 1 cm wider all round — a wall
        # along its edge had a 1 cm slot under it)
        hole = unary_union([Polygon(c).buffer(HOLE_CLEAR, join_style=2)
                            for c in opened if len(c) >= 3])
    except Exception:  # noqa: BLE001 — a bad outline: as before
        hole = None
    floor = None
    if below and slabs:
        try:
            floor = unary_union([Polygon(s["corners"],
                                         s.get("holes") or []).buffer(0)
                                 for s in slabs])
        except Exception:  # noqa: BLE001 — none read: the openings only
            floor = None
    if (hole is None or hole.is_empty) and floor is None:
        return set()
    out = set()
    for w in mine:
        if abs(float(w.get("base", 0.0))) > 1e-9:
            continue
        # (an OUTSIDE wall over no slab too: a shaft open on one side made
        # every wall «outside», and those go down only over a slab)
        inner = w["id"] not in ids
        if not inner and floor is None:
            continue
        for pc in plans.get(w["id"], ()):
            try:
                p = Polygon(pc["outer"]).buffer(0)
            except Exception:  # noqa: BLE001
                continue
            if inner and hole is not None and not hole.is_empty \
                    and p.intersection(hole).area > 1e-4:
                out.add(w["id"])
                break
            # (a sliver past a slab's edge is no gap: 1 cm × its thickness)
            if floor is not None and p.difference(floor).area \
                    > 0.01 * float(w.get("t", 0.2)) + 1e-6:
                out.add(w["id"])
                break
    return out


def level_drops(doc: dict, elevations, lid: str, mine: list,
                plans: dict) -> dict:
    """``wall_drops`` of a level's walls as ``build`` reads them — for the
    sheets (a framed wall's plates in a section where it is built: down
    through its slab, 4c)."""
    info = levels_info(doc, elevations)
    li = info.get(lid)
    if li is None:
        return {}
    struct = doc.get("structure") or []
    lv_slabs = [e for e in struct if e["level"] == lid
                and e["type"] == "slab" and why_not(e) is None
                and not e.get("block") and not e.get("ceiling")]
    opened = slab_openings(struct, lid, flight_cuts(doc, elevations))
    return wall_drops(mine, plans, lv_slabs, li["slab"],
                      _depth_under(doc, info, lid), opened,
                      _has_below(info, lid))


def wall_drops(mine: list[dict], plans: dict, slabs: list[dict],
               slab_t: float, ground=None, opened=(),
               below: bool = False) -> dict:
    """{wall id: how far it goes below its floor} — an outside wall with
    no base of its own (0), over a slab of its level: that slab's
    thickness — or down to the excavation's floor when that lies deeper
    (``ground(p)`` → its depth under the floor at p, or None; his screen,
    2026-10-10: a 10 cm gap over the footings, which stand on the pit's
    floor). A PARTITION over a place where its slab is open (``opened``:
    outlines — a stair's way through, a hole drawn) goes down through it
    too (his screen, 2026-10-23: the wall between two stacked flights
    left a slab-thick gap over the one below) — and, on a level with one
    under it (``below``), where no slab of its level is under it. ``build``
    and a bar dragged (``wall_live``) agree.

    A wall on a SUNKEN floor (Drazen #105, 2026-11-17): its Base offset,
    under 0, is the top of a slab of its level under it — that is its
    floor: an outside one goes down through the slabs under it as one with
    a base of 0 does through its own (its drop counted from its base,
    following the slab's thickness), and its doors and windows stand on it
    (``W.SUNK`` → ``W.opening_lift``). Any other base under 0 is a footing,
    as ever."""
    for w in mine:                  # (read afresh: a slab gone, a base typed)
        W.SUNK.pop(w["id"], None)
    if slab_t <= 0 or not slabs:
        return Drops()
    from shapely.geometry import Polygon
    ids, _cut, foot = outside_walls(mine, plans)
    out = Drops()
    for wid in partitions_over(mine, plans, ids, opened, slabs, below):
        out[wid] = slab_t
    try:
        floor = [Polygon(s["corners"]).buffer(0) for s in slabs]
    except Exception:  # noqa: BLE001
        return Drops()
    tops = [float(s.get("offset", 0) or 0) for s in slabs]

    def under(w):
        """The wall's plan's slabs (their indices)."""
        got = set()
        for pc in plans.get(w["id"], ()):
            try:
                p = Polygon(pc["outer"]).buffer(0)
            except Exception:  # noqa: BLE001
                continue
            got |= {i for i, f in enumerate(floor)
                    if f.intersection(p).area > 1e-4}
        return got

    # its base: 0, or a sunken floor's (the top of a slab under it)
    base = {}
    for w in mine:
        b = float(w.get("base", 0.0) or 0.0)
        if abs(b) <= 1e-9:
            base[w["id"]] = 0.0
        elif b < 0 and any(abs(tops[i] - b) < 1e-4 for i in under(w)):
            base[w["id"]] = b
            W.SUNK[w["id"]] = b
    # each slab's own depth under the floor (as ``levels_info`` reads the
    # level's deepest): a wall goes down through the slab UNDER IT — not
    # the level's deepest one (Drazen #105, 2026-11-16: two houses on one
    # level, a sunken terrace at -350; every wall of the other house went
    # down 350 through its 150 slab)
    depth = [max(float(s["t"]) - float(s.get("offset", 0) or 0), 0.0)
             for s in slabs]
    # a slab INSIDE the walls' contour: every outside wall goes down through
    # it, standing on the slab or not — a wall dragged off the slab's edge
    # (a grip; the slab stays) lost its drop and «shrank upwards» from its
    # foot (his screen, 2026-10-13)
    floored = foot is not None and any(
        f.intersection(foot).area > 1e-4 for f in floor)
    for w in mine:
        if w["id"] not in ids or w["id"] not in base:
            continue
        # (from its base: on a sunken floor, the slab's depth under it)
        b = base[w["id"]]
        d = max([0.0] + [depth[i] + b for i in under(w)])
        if d <= 0 and floored and b == 0.0:
            # off the slab's edge (a grip), inside the contour: the slabs
            # the contour holds
            d = max((t for f, t in zip(floor, depth)
                     if f.intersection(foot).area > 1e-4), default=0.0)
        if d > 0:
            out[w["id"]] = d
        if w["id"] in out and ground is not None:
            # read on its centre line, inside its ends (its outer face may
            # stand on the pit's edge)
            c = W.centre(w)
            deep = [ground(c.at(f)) for f in (0.25, 0.5, 0.75)]
            deep = [x for x in deep if x is not None]
            if deep:
                out[w["id"]] = max(out[w["id"]], max(deep) + b)
    # a slab with LAYERS: every other wall on it stands on its CORE, under
    # the floor's finishes (slab layers, 2026-10-23 — the floor is laid
    # between the walls)
    layered = [(f, slab_above(s) - float(s.get("offset", 0.0)))
               for f, s in zip(floor, slabs)]
    layered = [(f, d) for f, d in layered if d > 1e-6]
    for w in mine if layered else ():
        if w["id"] in out or w["id"] not in base:
            continue
        b = base[w["id"]]
        for pc in plans.get(w["id"], ()):
            try:
                p = Polygon(pc["outer"]).buffer(0)
            except Exception:  # noqa: BLE001
                continue
            d = max((d + b for f, d in layered
                     if f.intersection(p).area > 1e-4), default=0.0)
            if d > out.get(w["id"], 0.0):
                out[w["id"]] = d
                out.core.add(w["id"])
    return out


class Drops(dict):
    """``wall_drops``: {wall id: how far below its floor}; ``core``: the
    walls going down through a layered slab's finishes only (onto its
    core) — not through the slab: no slot cut for them."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.core = set()


#: m — a floor's finishes stop this far off the walls' faces (the walls go
#: down past them to the core): never two faces in one plane
FLOOR_GAP = 0.001

#: the ``dropped`` of a wall standing on a layered slab's CORE (its id in
#: ``Drops.core``, marked ``_core`` by ``build``): its doors cut down to its
#: foot, the floor's finishes run on under them (Irwan #122, 28/11/2026)
CORE = "core"


def _dropped(w: dict, drop: float):
    """How a wall's doors meet its floor: False (on it), True (down through
    its slab: 1 cm under the floor) or ``CORE`` (to its foot)."""
    if drop <= 0:
        return False
    return CORE if w.get("_core") else True


def doorways(mine: list, plans: dict, ops: list, core) -> list:
    """[(its plan, the wall's thickness)] — the door holes of the walls on
    a layered slab's core (``core``: their ids), down to the floor: where
    the floor's finishes run on under the door (Irwan #122, 28/11/2026).
    Between its jambs (``FLOOR_GAP`` in), through the wall and
    ``2 × FLOOR_GAP`` past its faces (the finishes' gap off them closed:
    one floor from the room into the doorway)."""
    if not core or not ops:
        return []
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from . import shapes as SH
    out = []
    for w in mine:
        if w["id"] not in core or W.opening_lift(w) > 1e-9:
            continue
        mine_ops = [o for o in ops if o.get("wall") == w["id"]
                    and not o.get("_corner")
                    and float(o.get("sill", 0.0)) <= 1e-9
                    and SH.shape_of(o) not in ("circle", "oval")]
        if not mine_ops:
            continue
        try:
            body = unary_union([Polygon(pc["outer"], pc.get("holes") or [])
                                .buffer(0) for pc in plans.get(w["id"], ())])
        except Exception:  # noqa: BLE001 — that wall's doors as before
            continue
        if body.is_empty:
            continue
        seg = W.centre(w)
        t = float(w.get("t", 0.2))
        reach = t / 2 + 0.05
        for o in mine_ops:
            if seg.L <= 1e-9:
                continue
            s0 = float(o["pos"]) - float(o["w"]) / 2 + FLOOR_GAP
            s1 = float(o["pos"]) + float(o["w"]) / 2 - FLOOR_GAP
            if s1 - s0 < 0.05:
                continue
            n = 1 if seg.kind == "line" else 12
            sub = seg.sub(max(s0 / seg.L, 0.0), min(s1 / seg.L, 1.0))
            left = sub.offset(reach)
            right = sub.offset(-reach)
            pts = [left.at(i / n) for i in range(n + 1)] \
                + [right.at(1 - i / n) for i in range(n + 1)]
            try:
                box = Polygon(pts).buffer(0)
                d = box.intersection(body.buffer(2 * FLOOR_GAP,
                                                 join_style=2))
            except Exception:  # noqa: BLE001
                continue
            if d.area > 1e-4:
                out.append((d, t))
    return out


def rooms_through(rooms: list, ways: list) -> list:
    """Each room with its doorways' halves on its side (up to the wall's
    centre line, ``FLOOR_GAP / 2`` short of it): its floor runs on under
    its doors (Irwan #122)."""
    if not rooms or not ways:
        return rooms
    out = []
    for r in rooms:
        p = r["poly"]
        add = []
        for d, t in ways:
            try:
                near = p.buffer(t / 2 - FLOOR_GAP / 2, join_style=2)
                h = d.intersection(near)
            except Exception:  # noqa: BLE001
                continue
            if h.area > 1e-4:
                add.append(h)
        if add:
            from shapely.ops import unary_union
            try:
                q = unary_union([p] + add).buffer(0)
                r = dict(r, poly=q)
            except Exception:  # noqa: BLE001 — that room as before
                pass
        out.append(r)
    return out


def level_rooms(doc: dict, lid: str) -> list:
    """The level's rooms (``spaces.of_level``) — none when they can't be
    found: the floor stays one with its slab."""
    try:
        from . import spaces
        return spaces.of_level(doc, lid)
    except Exception:  # noqa: BLE001 — the slab still builds
        return []


def walls_footprint(plans: dict):
    """The level's walls in plan, ``FLOOR_GAP`` wider all round — what a
    layered slab's finishes on top give way to (None: no walls)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    try:
        polys = [Polygon(pc["outer"], pc.get("holes") or []).buffer(0)
                 for pcs in plans.values() for pc in pcs]
        if not polys:
            return None
        return unary_union(polys).buffer(FLOOR_GAP, join_style=2)
    except Exception:  # noqa: BLE001 — the finishes whole
        return None


def _outside_cut(mine: list, plans: dict, drops: dict):
    """The plan of a level's OUTSIDE walls that go down through its slab
    (``outside_walls``, ``wall_drops``), 1 mm out — a framed slab's joists
    stop at their inner face (D5). None: none."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        ids, _c, _f = outside_walls(mine, plans)
        polys = [Polygon(pc["outer"]).buffer(0) for wid in ids
                 if drops.get(wid, 0.0) > 0 for pc in plans.get(wid) or ()]
        return unary_union(polys).buffer(0.001, join_style=2) if polys \
            else None
    except Exception:  # noqa: BLE001 — the slab's outline, as before
        return None


def slab_layered_faces(s: dict, parts: list, top: float, wallfoot,
                       rooms=None, rimcut=None):
    """A slab with LAYERS (slab layers, 2026-10-23), top → bottom, each its
    own solid coloured as its layer (``layer_color``): the finishes ON the
    core laid between the walls (``wallfoot`` taken out — each room its
    own piece of floor), the core and what is under it the whole slab.
    Where two layers meet ONE face stays — the lower one's top: the cuts
    show the line between them, no two faces lie on each other.

    ``rooms`` (``spaces.of_level``): the finishes on the core split ROOM BY
    ROOM (floor per room, 2026-10-23) → (the slab's faces, [(room, its
    floor's faces)]) — what lies in no room (a balcony left open) stays
    with the slab; ``FLOOR_GAP`` between them.

    Its layers HIDDEN in the 3D (``_hide``, layerview.py): not built; the
    one over a hidden one keeps its underside."""
    ls = slab_layers(s)
    hid = LV.indexes(ls, s.get("_hide"))
    k = float(s["t"]) / (sum(float(L["t"]) for L in ls) or float(s["t"]))
    core = next(i for i, L in enumerate(ls) if L["role"] == "core")
    fr = slab_frame(s)
    floor = trim_slab(parts, wallfoot) if wallfoot is not None else parts
    rest, mine = floor, []
    if rooms and core > 0:
        mine = [(r, pcs) for r in rooms
                for pcs in [_clip_pieces(floor, r["poly"], keep=True)] if pcs]
        if mine:
            from shapely.ops import unary_union
            rest = _clip_pieces(floor, unary_union(
                [r["poly"] for r, _p in mine]).buffer(FLOOR_GAP,
                                                      join_style=2),
                keep=False)
    out, own, z = [], [[] for _m in mine], top
    for i, L in enumerate(ls):
        lo = z - float(L["t"]) * k
        if i == len(ls) - 1:
            lo = top - float(s["t"])
        sets = [(out, rest)] + [(own[j], pcs) for j, (_r, pcs)
                                in enumerate(mine)] if i < core \
            else [(out, parts)]
        if i == core and fr is not None:
            # a LIGHT-FRAMED core: joists, rim, insulation (step 4a)
            # (inside the outside walls going down through it: ``rimcut``)
            out += _joists(s, fr, trim_slab(parts, rimcut)
                           if rimcut is not None else parts, lo, z,
                           above=i > 0 and i - 1 not in hid,
                           below=i < len(ls) - 1 and i + 1 not in hid)
            z = lo
            continue
        for faces, pcs in sets:
            if i in hid:                     # its eye off: not built
                break
            for pc in pcs:
                raw = W.solid(pc, lo, z)
                if i < len(ls) - 1 and i + 1 not in hid and \
                        not (i + 1 == core and fr is not None):
                    raw = raw[:1] + raw[2:]  # its underside: the next's top
                faces += _faces(raw, layer_color(i))
        z = lo
    if rooms is None:
        return out
    return out, [(r, f) for (r, _p), f in zip(mine, own) if f]


#: a floor's joists' colour (PLANO_PISOS_BARROTES): their own, as the
#: rafters' — pine / steel with nothing chosen (materials.paint)
JOIST_COLOR = (0.80, 0.70, 0.44, 1.0)


def slab_frame(s: dict) -> dict | None:
    """The frame a slab's core is BUILT with (joists) — None: solid (a
    ceiling, a block, no frame)."""
    if s.get("ceiling") or s.get("block"):
        return None
    from .framing import clean_frame
    return clean_frame(s.get("frame"))


def _polys_to_pieces(g) -> list:
    out = []
    for q in getattr(g, "geoms", [g]):
        if q.geom_type != "Polygon" or q.is_empty or q.area < 1e-6:
            continue
        out.append({"outer": _ccw(list(q.exterior.coords)[:-1]),
                    "holes": [list(reversed(_ccw(list(r.coords)[:-1])))
                              for r in q.interiors]})
    return out


#: a joist longer than this gets a row of BLOCKING across at mid-span, and
#: one more for each such length (PLANO_ESTRUTURA_LEVE_FASE4 4b — US
#: «mid-span blocking», the bridging of the EU floors): a rule of thumb
JOIST_BLOCK_EVERY = 2.40


def joist_layout(poly, fr: dict, turn: bool = False,
                 info: dict | None = None) -> tuple:
    """A floor piece's FRAME in plan (PLANO_PISOS_BARROTES D2, D3): (the
    rim — a ring around it, a double one around each hole —, the joists —
    strips at the spacing across its SHORT way (``turn``: the other) —,
    the insulation between, the joists' direction (unit), its longest
    span). Shapely geometries; 1 mm between them (nothing coplanar).

    The rim also carries the rows of BLOCKING between the joists where
    they run longer than ``JOIST_BLOCK_EVERY`` (4b); ``info`` (a dict)
    gets their length in metres, "blocking_m"."""
    from shapely import affinity
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    w = fr["w"]
    outer = Polygon(poly.exterior)
    inner = outer.buffer(-w, join_style=2)
    rings = [outer.difference(inner)]
    for h in poly.interiors:
        hp = Polygon(h)
        rings.append(hp.buffer(2 * w, join_style=2).difference(hp))
    rim = unary_union(rings).intersection(poly).buffer(0)
    room = poly.difference(rim.buffer(0.001, join_style=2)).buffer(0)
    # the direction: across the short side of its smallest rectangle
    rr = list(outer.minimum_rotated_rectangle.exterior.coords)[:4]
    e0 = (rr[1][0] - rr[0][0], rr[1][1] - rr[0][1])
    e1 = (rr[2][0] - rr[1][0], rr[2][1] - rr[1][1])
    l0, l1 = math.hypot(*e0), math.hypot(*e1)
    long_ = e0 if l0 >= l1 else e1
    ln = math.hypot(*long_) or 1.0
    u = (long_[0] / ln, long_[1] / ln)          # the joists spaced along u
    if turn:
        u = (-u[1], u[0])
    v = (-u[1], u[0])                           # … each running along v
    ang = math.degrees(math.atan2(u[1], u[0]))
    # in u / v: the strips as boxes, turned back
    loc = affinity.rotate(poly, -ang, origin=(0, 0))
    x0, y0, x1, y1 = loc.bounds
    strips = []
    c = x0 + fr["s"]
    while c + w < x1 - w - 0.005:
        strips.append(box(c, y0 - 1.0, c + w, y1 + 1.0))
        c += fr["s"]
    joists = affinity.rotate(unary_union(strips), ang, origin=(0, 0)) \
        .intersection(room).buffer(0) if strips else Polygon()
    # the blocking rows: across the joists, between them (4b)
    blocks = Polygon()
    rows = []
    jl = affinity.rotate(joists, -ang, origin=(0, 0)) if strips else None
    if jl is not None and not jl.is_empty:
        ya, yb = jl.bounds[1], jl.bounds[3]
        L = yb - ya
        if L > JOIST_BLOCK_EVERY + 1e-6:
            k = math.ceil(L / JOIST_BLOCK_EVERY - 1e-9) - 1
            rows = [ya + L * j / (k + 1) - w / 2 for j in range(1, k + 1)]
    if rows:
        bar = affinity.rotate(unary_union([box(x0 - 1.0, y, x1 + 1.0, y + w)
                                           for y in rows]), ang,
                              origin=(0, 0))
        got = bar.intersection(room).difference(
            joists.buffer(0.001, join_style=2)).buffer(0)
        keep = [q for q in getattr(got, "geoms", [got])
                if q.geom_type == "Polygon" and q.area > w * 0.02]
        blocks = unary_union(keep).buffer(0) if keep else Polygon()
    if info is not None:
        info["blocking_m"] = blocks.area / w if not blocks.is_empty else 0.0
    fill = room.difference(joists.buffer(0.001, join_style=2)).buffer(0)
    if not blocks.is_empty:
        fill = fill.difference(blocks.buffer(0.001, join_style=2)).buffer(0)
        rim = unary_union([rim, blocks]).buffer(0)
    span = 0.0
    for q in getattr(joists, "geoms", [joists]):
        if q.geom_type == "Polygon" and not q.is_empty:
            ql = affinity.rotate(q, -ang, origin=(0, 0))
            span = max(span, ql.bounds[3] - ql.bounds[1])
    return rim, joists, fill, v, span


#: a floor zone's least width (floor_zones): narrower, no cut there
ZONE_MIN = 0.60


def joist_span(s: dict, turn: bool | None = None) -> float:
    """A framed slab's longest joist (PLANO_PISOS_BARROTES D4 — the span
    warning): over its zones, as built. 0: no frame."""
    from shapely.geometry import Polygon
    fr = slab_frame(s)
    if fr is None:
        return 0.0
    if turn is None:
        turn = s.get("jdir") == "turn"
    try:
        poly = Polygon([tuple(p) for p in s["corners"]],
                       [[tuple(p) for p in h] for h in s.get("holes") or []]
                       ).buffer(0)
    except Exception:  # noqa: BLE001
        return 0.0
    if poly.is_empty:
        return 0.0
    span = 0.0
    for q in getattr(poly, "geoms", [poly]):
        for z in floor_zones(q):
            span = max(span, joist_layout(z, fr, turn)[4])
    return span


def slab_count(s: dict) -> dict:
    """A framed slab's quantities (PLANO_PISOS_BARROTES D9) — over its
    outline as drawn: {"joists" (n), "joist_m", "rim_m", "header_m"
    (doubled round its openings), "fill" (m³), "span", "depth", "kind"};
    {} with no frame."""
    from shapely.geometry import Polygon
    fr = slab_frame(s)
    if fr is None:
        return {}
    ls = slab_layers(s)
    k = float(s["t"]) / (sum(float(L["t"]) for L in ls) or float(s["t"]))
    depth = next(float(L["t"]) for L in ls if L["role"] == "core") * k
    try:
        poly = Polygon([tuple(p) for p in s["corners"]],
                       [[tuple(p) for p in h] for h in s.get("holes") or []]
                       ).buffer(0)
    except Exception:  # noqa: BLE001
        return {}
    c: dict = {}
    # (counted only: its faces not made)
    _joists(dict(s, _count=c, _hide=[LV.STUDS, LV.FILL]), fr,
            _polys_to_pieces(poly), 0.0, depth, False, False)
    return c


def slab_section_symbols(doc: dict, elevations, s: dict, q,
                         nrm) -> dict | None:
    """What a vertical SECTION through ``q`` (normal ``nrm`` in plan)
    shows of a slab's JOISTS (PLANO_PISOS_BARROTES D9), as
    roof_section_symbols — {"blank": [polygons (x, y, z)], "lines": [(a,
    b)]}: a joist or the rim cut across outlined with its X (wood), cut
    along outlined; the insulation outlined with its zigzag. None: no
    joists, or none of them cut."""
    if slab_frame(s) is None:
        return None
    from shapely.geometry import LineString
    parts: list = []
    mark = dict(s, _parts=parts, _hide=[])
    try:
        build(dict(doc, structure=[mark if e.get("id") == s["id"] else e
                                   for e in doc.get("structure") or []]),
              elevations, only={s["id"]})
    except Exception:  # noqa: BLE001 — the cut stays filled
        return None
    if not parts:
        return None
    n = math.hypot(nrm[0], nrm[1]) or 1.0
    t = (-nrm[1] / n, nrm[0] / n)                # the cut's line in plan
    line = LineString([(q[0] - t[0] * 1e4, q[1] - t[1] * 1e4),
                       (q[0] + t[0] * 1e4, q[1] + t[1] * 1e4)])
    blank, lines = [], []

    def segs(g):
        try:
            got = g.intersection(line)
        except Exception:  # noqa: BLE001
            return []
        return [list(x.coords) for x in getattr(got, "geoms", [got])
                if x.geom_type == "LineString" and x.length > 1e-4]

    for p in parts:
        lo, hi = p["lo"], p["hi"]
        for g, what in [(x, "wood") for x in p["wood"]] + [(p["fill"],
                                                             "fill")]:
            for (ax, ay), (bx, by) in segs(g):
                a0, a1 = (ax, ay, lo), (bx, by, lo)
                b1, b0 = (bx, by, hi), (ax, ay, hi)
                box = [a0, a1, b1, b0]
                blank.append(box)
                lines += list(zip(box, box[1:] + box[:1]))
                L = math.hypot(bx - ax, by - ay)
                if what == "fill":
                    d = hi - lo
                    k = max(2, math.ceil(L / (d / 2)))
                    e = d * 0.12
                    pts = [(ax + (bx - ax) * j / k, ay + (by - ay) * j / k,
                            lo + (e if j % 2 == 0 else d - e))
                           for j in range(k + 1)]
                    lines += list(zip(pts, pts[1:]))
                elif slab_frame(s)["kind"] == "wood" and L < 0.5:
                    # cut across (a joist, the rim): its X — cut along it,
                    # a long piece: its outline only
                    lines += [(a0, b1), (a1, b0)]
    if not blank:
        return None
    return {"blank": blank, "lines": lines}


def span_limit(depth: float) -> float:
    """About how far a joist this deep goes (D4: a rule of thumb, ~20×
    its depth — a 2×10: ~4.7 m). Not a design."""
    return 20.0 * depth


def floor_zones(poly, most: int = 6) -> list:
    """A floor piece cut into ZONES at its re-entrant corners (an L: two
    arms — PLANO_PISOS_BARROTES D3: each its own joists across its own
    short way, a beam or wall under the line between): at each corner
    turning in by more than 20°, along one of its two sides — the cut
    leaving the narrowest zones. At most ``most`` zones (a curve: as it
    is), 1 mm between them (no rims face to face)."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import split

    def reflex(q):
        cs = list(Polygon(q.exterior).exterior.coords)[:-1]
        if Polygon(cs).exterior.is_ccw is False:
            cs = cs[::-1]
        n = len(cs)
        for i in range(n):
            a, b, c = cs[i - 1], cs[i], cs[(i + 1) % n]
            cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            d1, d2 = math.dist(a, b), math.dist(b, c)
            if d1 < 1e-6 or d2 < 1e-6:
                continue
            # (a side shorter than a zone: a wall's notch, a step — not an
            # L's corner)
            if cr / (d1 * d2) < -math.sin(math.radians(20)) \
                    and min(d1, d2) >= ZONE_MIN:
                yield a, b, c

    def short(q):
        rr = list(q.minimum_rotated_rectangle.exterior.coords)[:3]
        return min(math.dist(rr[0], rr[1]), math.dist(rr[1], rr[2]))

    def cut(q):
        best = None
        for a, b, c in reflex(q):
            for d in ((b[0] - a[0], b[1] - a[1]), (b[0] - c[0], b[1] - c[1])):
                ln = math.hypot(*d)
                d = (d[0] / ln * 1e3, d[1] / ln * 1e3)
                line = LineString([(b[0] - d[0], b[1] - d[1]),
                                   (b[0] + d[0], b[1] + d[1])])
                try:
                    got = [g for g in split(Polygon(q.exterior), line).geoms
                           if g.area > 1e-4]
                except Exception:  # noqa: BLE001
                    continue
                # (a wall's notch: no cut — a zone too narrow for a joist
                # would be a stray rim, Slab 4 of his test file)
                if len(got) < 2 or min(short(g) for g in got) < ZONE_MIN:
                    continue
                score = max(short(g) for g in got)
                if best is None or score < best[0] - 1e-6:
                    best = (score, got)
        return best[1] if best else None
    zones, todo = [], [poly]
    while todo:
        q = todo.pop()
        got = cut(q) if len(zones) + len(todo) + 1 < most else None
        if got is None:
            zones.append(q)
        else:
            todo += got
    if len(zones) == 1:
        return [poly]
    out = []
    for z in zones:
        g = z.buffer(-0.0005, join_style=2).intersection(poly)
        out += [q for q in getattr(g, "geoms", [g])
                if q.geom_type == "Polygon" and q.area > 1e-4]
    return out


def _joists(s: dict, fr: dict, parts: list, lo: float, hi: float,
            above: bool, below: bool) -> list:
    """A slab's LIGHT-FRAMED core (PLANO_PISOS_BARROTES, his OK
    2026-11-02 — step 4a): in each piece, the rim joist around it, a
    double one around each hole, the joists across its short way at the
    spacing, insulation between (``fr["fill"]``) — raised from ``lo`` to
    ``hi``, 1 mm off a layer on / under them (``above`` / ``below``:
    that layer keeps its face). Eyes: «studs» (the joists, the rim),
    «fill». ``s["_count"]`` (a dict): its quantities."""
    from shapely.geometry import Polygon
    from . import framing as FR
    keys = set(s.get("_hide") or ())
    cnt = s.get("_count") if isinstance(s.get("_count"), dict) else None
    out = []

    # (1 mm off the layers on / under them, all their faces kept: the
    # floors over them go room by room — a gap between two rooms would
    # show into a joist left open)
    zb, zt = lo + (0.001 if below else 0.0), hi - (0.001 if above else 0.0)

    def solids(g, color):
        got = []
        for pc in _polys_to_pieces(g):
            got += _faces(W.solid(pc, zb, zt), color)
        return got

    def zone(poly) -> tuple:
        """(faces, joists, their m, rim m, around holes m, insulation m³,
        span) of one zone."""
        bi: dict = {}
        rim, joists, fill, v, sp = joist_layout(
            poly, fr, s.get("jdir") == "turn", bi)
        if isinstance(s.get("_parts"), list):   # (the sections, 4c)
            s["_parts"].append({"wood": [rim, joists], "fill": fill,
                                "v": v, "lo": zb, "hi": zt})
        faces = []
        if LV.STUDS not in keys:
            faces += solids(rim, JOIST_COLOR) + solids(joists, JOIST_COLOR)
        if fr["fill"] == "insulation" and LV.FILL not in keys:
            faces += solids(fill, FR.FILL_COLOR)
        js = [q for q in getattr(joists, "geoms", [joists])
              if q.geom_type == "Polygon" and not q.is_empty]
        return (faces, len(js), sum(q.area for q in js) / fr["w"],
                Polygon(poly.exterior).length,
                sum(2 * Polygon(h).buffer(fr["w"], join_style=2).length
                    for h in poly.interiors),
                fill.area * (hi - lo) if fr["fill"] == "insulation" else 0.0,
                sp, bi.get("blocking_m", 0.0))
    n = 0
    jm = rim_m = head_m = fill_v = span = block_m = 0.0
    for pc in parts:
        try:
            poly = Polygon(pc["outer"], pc.get("holes") or []).buffer(0)
        except Exception:  # noqa: BLE001 — a piece less
            continue
        if poly.is_empty or poly.area < 1e-4:
            continue
        for z in floor_zones(poly):
            got = zone(z)
            out += got[0]
            n += got[1]
            jm += got[2]
            rim_m += got[3]
            head_m += got[4]
            fill_v += got[5]
            span = max(span, got[6])
            block_m += got[7]
    if cnt is not None:
        cnt.update(joists=n, joist_m=jm, rim_m=rim_m, header_m=head_m,
                   blocking_m=block_m,
                   fill=fill_v, span=span, depth=hi - lo, kind=fr["kind"])
    return out


def _clip_pieces(parts: list, poly, keep: bool) -> list:
    """Slab pieces kept INSIDE ``poly`` (``keep``) or with it taken out."""
    from shapely.geometry import Polygon
    out = []
    for pc in parts:
        try:
            p = Polygon(pc["outer"], pc.get("holes") or []).buffer(0)
            g = p.intersection(poly) if keep else p.difference(poly)
        except Exception:  # noqa: BLE001 — as it was
            if not keep:
                out.append(pc)
            continue
        for q in getattr(g, "geoms", [g]):
            if q.geom_type != "Polygon" or q.is_empty or q.area < 1e-4:
                continue
            out.append({"outer": _ccw(list(q.exterior.coords)[:-1]),
                        "holes": [list(reversed(_ccw(list(r.coords)[:-1])))
                                  for r in q.interiors]})
    return out


def floor_id(slab_id: str, room: dict) -> str:
    """A room's floor on a layered slab: «floor:<slab>:<room record>» —
    a room not named yet: «floor:<slab>:@x,y» (its label point; the record
    is made when its floor is given a material)."""
    rec = room.get("rec")
    if rec is not None:
        return f"floor:{slab_id}:{rec['id']}"
    return f"floor:{slab_id}:@{room['at'][0]:.3f},{room['at'][1]:.3f}"


def parse_floor_id(fid: str):
    """(slab id, room record id | (x, y)) of a floor's id, or None."""
    if not str(fid).startswith("floor:"):
        return None
    sid, _c, rid = str(fid)[6:].rpartition(":")
    if not sid:
        return None
    if rid.startswith("@"):
        try:
            x, y = (float(v) for v in rid[1:].split(","))
        except ValueError:
            return None
        return sid, (x, y)
    return sid, rid


def trim_slab(parts: list, cutter) -> list:
    """A slab's pieces with the strip under the outside walls taken out —
    only a slab that stays inside the walls' contour (one running past
    them, a balcony, would be cut in two: left whole)."""
    if cutter is None or cutter.is_empty:
        return parts
    from shapely.geometry import Polygon
    out = []
    for pc in parts:
        try:
            poly = Polygon(pc["outer"], pc.get("holes") or []).buffer(0)
            if not poly.intersects(cutter):
                out.append(pc)
                continue
            rest = poly.difference(cutter)
        except Exception:  # noqa: BLE001
            out.append(pc)
            continue
        for g in getattr(rest, "geoms", [rest]):
            if g.is_empty or g.area < 1e-6:
                continue
            out.append({"outer": _ccw(list(g.exterior.coords)[:-1]),
                        "holes": [list(reversed(_ccw(list(r.coords)[:-1])))
                                  for r in g.interiors]})
    return out


#: a ramp's way through a wall starts this far under its surface: the cut's
#: bottom hides in the ramp's body, never in the plane of its top
RAMP_WALL_DIP = 0.03


def ramp_runs(doc: dict, elevations) -> list:
    """Every ramp's pieces in plan with their top's height: [(outline,
    piece)] — what a wall it crosses gives way to (``ramp_voids``)."""
    from . import ramps as R
    out = []
    for r in doc.get("structure") or []:
        if r.get("type") != "ramp" or why_not(r) is not None:
            continue
        try:
            zs, ze = R.heights(r, doc, elevations)
            L = R.length_of(r, zs, ze)
            if L < 0.1 or abs(zs - ze) < 0.01:
                continue
            for p in R.pieces(r, zs, ze, L):
                out.append((R.piece_corners(p), dict(p, t=float(r["t"]),
                                                     rid=r["id"])))
        except Exception:  # noqa: BLE001 — a ramp that can't say: no cut
            continue
    return out


def ramp_voids(w: dict, pieces, runs: list, z0: float, b: float,
               top: float) -> list:
    """The openings a straight wall takes where a ramp goes THROUGH it (his
    project, 2026-10-10: the street ramp ran into the retaining wall):
    along the wall, the stretch the ramp crosses; from just under the
    ramp's surface up to the wall's top — under the ramp the wall stays
    (it holds the ground). Not stored: they follow the ramp, as the slab's
    hole does. A ramp running under the wall cuts nothing."""
    if not runs or not pieces or w.get("kind", "line") != "line":
        return []
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    try:
        body = unary_union([Polygon(pc["outer"]).buffer(0) for pc in pieces])
    except Exception:  # noqa: BLE001
        return []
    seg = W.centre(w)
    out = []
    for k, (outline, p) in enumerate(runs):
        try:
            cross = body.intersection(Polygon(outline).buffer(0))
        except Exception:  # noqa: BLE001
            continue
        if cross.is_empty or cross.area < 1e-4:
            continue
        pts = [c for g in getattr(cross, "geoms", [cross])
               if hasattr(g, "exterior") for c in g.exterior.coords]
        (cx, cy), (dx, dy) = p["c"], p["d"]

        def z_at(q):
            s = min(max((q[0] - cx) * dx + (q[1] - cy) * dy, 0.0), p["l"])
            return p["z0"] + (p["z1"] - p["z0"]) * s / max(p["l"], 1e-9)
        zs = [z_at(q) for q in pts]
        if max(zs) < b + 0.05 or min(zs) >= top - 0.05:
            continue                     # under the wall, or over it
        bottom = max(min(zs) - min(RAMP_WALL_DIP, p["t"] / 2), b)
        ss = [(q[0] - seg.p0[0]) * seg.u[0] + (q[1] - seg.p0[1]) * seg.u[1]
              for q in pts]
        # 1 cm past the ramp's sides: the jambs never in the plane of its
        # side faces
        s0, s1 = min(ss) - 0.01, max(ss) + 0.01
        if s1 - s0 < 0.07:
            continue
        out.append({"id": f"ramp:{p['rid']}:{k}", "name": "", "kind": "void",
                    "wall": w["id"], "pos": (s0 + s1) / 2, "w": s1 - s0,
                    "sill": bottom - z0, "h": top - bottom + 0.01})
    return out


def beam_ramp_cuts(pieces, runs: list, bot: float, top: float) -> list:
    """The ramps that go THROUGH a beam — their surface, where they cross
    it, above the beam's bottom (his project, 2026-10-07: the entrance
    ramps from the plot's edge ran into the Basement 1 ring, 28–35 cm under
    its top): their outlines, to cut out of it. A ramp passing under the
    beam, or over it, cuts nothing."""
    if not runs or not pieces:
        return []
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    try:
        body = unary_union([Polygon(pc["outer"]).buffer(0) for pc in pieces])
    except Exception:  # noqa: BLE001
        return []
    out = []
    for outline, p in runs:
        try:
            cross = body.intersection(Polygon(outline).buffer(0))
        except Exception:  # noqa: BLE001
            continue
        if cross.is_empty or cross.area < 1e-4:
            continue
        pts = [c for g in getattr(cross, "geoms", [cross])
               if hasattr(g, "exterior") for c in g.exterior.coords]
        (cx, cy), (dx, dy) = p["c"], p["d"]

        def z_at(q, p=p, cx=cx, cy=cy, dx=dx, dy=dy):
            s = min(max((q[0] - cx) * dx + (q[1] - cy) * dy, 0.0), p["l"])
            return p["z0"] + (p["z1"] - p["z0"]) * s / max(p["l"], 1e-9)
        zs = [z_at(q) for q in pts]
        if max(zs) > bot + 0.02 and min(zs) < top:
            out.append(list(outline))
    return out


def wall_parts(w: dict, pieces, openings: list, z0: float, under: float,
               drop: float = 0.0, runs=(), caps=()):
    """A wall's faces cut by its openings, and each opening's own faces —
    (faces, [(opening, parts)]); None: nothing to build. ``build`` uses it,
    and so does a size bar dragged (the hole follows the door live).
    ``drop``: an outside wall going down through its slab (wall_drops);
    ``runs``: the ramps that may go through it (ramp_runs); ``caps``: its
    corners over a lower wall (corner_caps — it goes on over them)."""
    if not pieces:
        return None
    caps = list(caps or ())
    shaped = False
    # a CORNER window in it (cornerwin.py — marked by ``build``): built as a
    # shaped wall is, its hole on through its end (the corner piece cut,
    # as a «C» of the Shape tab); the window, if it is this wall's, in L
    holes = w.get("_corner_holes") or ()
    turning = [o for o in openings
               if o.get("_corner") and o["wall"] == w["id"]]
    if holes or turning:
        prof = _corner_rect(w, pieces, z0, under)
        got = None if prof is None else _profile_parts(
            w, prof, pieces, [o for o in openings if not o.get("_corner")],
            z0, drop, runs, extra=holes, wrap=bool(w.get("profile")))
        if got is not None:
            from . import cornerwin as CW
            from . import wallshape as WS
            faces, made = got
            top = z0 + float(w.get("base", 0.0) or 0.0) + WS.peak(prof)
            for o in turning:
                parts = CW.parts(W.lifted(o, w), z0, top)
                if parts:
                    made.append((o, parts))
            return faces, made
    if w.get("profile"):
        # its SHAPE seen from the front (F2): built from it — or, one that
        # no longer fits its length, a plain wall at its height (the shape
        # kept in the record, the Shape tab says why)
        prof = shape_now(w)
        from . import wallshape as WS
        if prof is not None and WS.top_only(w):
            # a grid / clad / light-framed wall (the shape editor, phase
            # 3): its shape is its TOP — built as ever, cut under it
            top = WS.as_top(prof, float(w.get("base", 0.0) or 0.0))
            w = {k: v for k, v in w.items() if k != "profile"}
            if top is not None:
                w["top"] = top
                shaped = w.get("clad") and len(W.layers_of(w)) > 1
        elif prof is not None:
            return _profile_parts(w, prof, pieces, openings, z0, drop, runs)
        else:
            w = {k: v for k, v in w.items() if k != "profile"}
    if W.top_of(w) is not None:
        # its top from clear end to clear end: the corner squares level at
        # the ends' heights, flush with the walls joined there (his test,
        # 2026-11-01 — a step at the corner); over a lower wall's corner
        # its top runs on to the far face (corner_caps)
        # — a top read off the roof (roof_tops): on to both far faces, the
        # roof's slope with it (a level corner stood 8 cm into the eave)
        own = {"A", "B"} if w.get("_roof_top") else {c["end"] for c in caps}
        w = dict(w, _span=W.clear_span(w, pieces, own))
    b = z0 + float(w.get("base", 0.0)) - drop
    top = under if w.get("height", "level") == "level" \
        else z0 + float(w["height"])
    if W.top_of(w) is not None:
        # its own top: built up to its highest point over its whole plan
        # (a corner's mitre runs past its end, the slope with it), then
        # cut under it (W.topped)
        # — its PEAK too: a gable's ridge is mid-wall, at no corner of its
        # plan (a top read off a roof keeps «height: level»: a framed wall
        # with its layers stopped at the eave, the triangle left open —
        # the showcase house, 2026-11-03)
        seg = W.drawn(w)
        top = max([top, z0 + W.top_peak(W.top_of(w))]
                  + [z0 + W.top_h(w, (p[0] - seg.p0[0]) * seg.u[0]
                                  + (p[1] - seg.p0[1]) * seg.u[1])
                     for pc in pieces for p in pc["outer"]])
    if top - b < 0.01:
        return None
    # a RAISED wall's doors and windows go up with it (László #65): fitted
    # under its top (opening_room counts from the raised floor), then built
    # with the sill seen from the level's floor (W.lifted — no lift: the
    # very same records)
    ops = [W.lifted(f, w) for f in (fitted(o, w, openings, top - z0)
                                    for o in openings
                                    if o["wall"] == w["id"]) if f is not None]
    ops += ramp_voids(w, pieces, runs, z0, b, top)
    # its PATTERN (patternwall.py, 28/11/2026 — Pro): pierced through it,
    # the region cut out as voids and the pattern's solid set in them; or
    # a screen off its face. Never a wall without one: as ever
    PW, prs = _pattern_of(w), []
    if PW is not None:
        try:
            prs = PW.rects(w, pieces, ops, z0, b, top)
        except Exception:  # noqa: BLE001 — a bad pattern: the plain wall
            PW, prs = None, []
        ops += PW.voids(w, prs, z0) if prs else []
    if w.get("cw"):                     # a curtain wall (curtain.py)
        # its openings cut its frame and glass, and are built in it (his
        # test, 2026-10-18: a door drawn in one was neither cut nor built)
        from . import curtain
        made = []
        if ops:
            seg = W.centre(w)
            for o in ops:
                parts = opening_parts(o, seg, z0, w, top)
                if parts:
                    made.append((o, parts))
        return curtain.faces(w, pieces, z0, b, top, ops), made
    GX = _grid_mod() if _gridded(w) else None
    if GX is not None and GX.of(w) is not None:
        # a GRID wall (gridwall.py, 12/11/2026): its frame and cells in the
        # bays between the columns, each up to the beam over it; its
        # openings cut it and are built in it (as in a curtain wall)
        made = []
        if ops:
            seg = W.centre(w)
            for o in ops:
                parts = opening_parts(o, seg, z0, w, top)
                if parts:
                    made.append((o, parts))
        return GX.faces(w, pieces, z0, b, top, ops, w.get("_gw")), made
    made = []
    seg = W.centre(w)
    from . import framing as FR
    relief = []
    if w.get("clad"):
        # TIMBER BOARDS' relief (clad.py, 12/11/2026): the outer 2 cm are
        # battens / lap siding, the rest the wall as ever — no «clad»:
        # never here (the wall exactly as before)
        from . import clad as CL
        if CL.kind_of(w):
            pieces, relief = CL.parts(w, pieces, seg, ops, z0, b, top)
    if len(W.layers_of(w)) > 1 or FR.frame_of(w) is not None:
        # its LAYERS (0.15.0) — or a LIGHT-FRAMED core (framing.py)
        faces = layered_faces(w, pieces, seg, ops, z0, b, top, _dropped(w, drop))
    elif ops and seg.kind != "line":     # a curved wall's pattern (P3 D1)
        faces = [f for pc in pieces
                 for f in _arc_pierced(pc, seg, ops, z0, b, top)]
    elif ops:
        faces = [f for pc in pieces
                 for f in wall_with_openings(pc, seg, ops, z0, b, top,
                                             _dropped(w, drop))]
    else:
        faces = [f for pc in pieces for f in W.solid(pc, b, top)]
    if relief:
        if len(W.layers_of(w)) > 1:
            # (a wall with layers: the relief is its OUTER layer's — its
            # colour, so it wears that finish and hides with its eye)
            relief = [dict(f, color=layer_color(0)) if isinstance(f, dict)
                      else {"loop": f, "holes": [], "color": layer_color(0)}
                      for f in relief]
        faces = faces + relief
    panel = []
    if PW is not None:
        # the pattern's solid: a piece of its OWN (28/11/2026, his call —
        # selected on its own, as a door is: ``pattern_piece``), the wall
        # less the seams between its voids
        try:
            faces = PW.drop_seams(faces, w, prs)
            panel = PW.panel_faces(w, pieces, prs, z0, b, top)
        except Exception:  # noqa: BLE001 — its voids stay open
            panel = []
    if caps and seg.kind == "line":     # on over a lower wall's corner
        faces = faces + CC.cap_faces(
            w, caps, top,
            layer_color if len(W.layers_of(w)) > 1 else None)
    if W.top_of(w) is not None:         # its own top: cut under it
        faces = W.topped(faces, w, z0)
        if shaped and FR.frame_of(w) is None:
            faces = _wrapped_top(faces)
    if caps and seg.kind == "line":
        faces = CC.joined(faces, caps)
    hid = LV.indexes(W.layers_of(w), w.get("_hide"))
    if hid and len(W.layers_of(w)) > 1:     # (a corner cap's hidden layer)
        faces = [f for f in faces if layer_of_color(
            f.get("color") if isinstance(f, dict) else None) not in hid]
    for o in ops:
        if seg.kind != "line" and str(o.get("id", "")).startswith(
                "pattern:"):
            continue                    # (its pattern's: nothing of its own)
        parts = opening_parts(o, seg, z0, w, top)
        if parts:
            made.append((o, parts))
    if panel:
        made.append((pattern_piece(w), panel))
    return faces, made


def grid_wins(openings: list, struct: list) -> list:
    """The openings as they are built: a «Void» with a PATTERN and a glass
    grid in it (glazing.py — put there after) shows the grid, its pattern
    kept in the file (the grid deleted, it is back). The same list when
    none (nearly always)."""
    pat = {o["id"] for o in openings if o.get("pattern")
           and o.get("kind") == "void"}
    if not pat:
        return openings
    held = {e.get("op") for e in struct if e.get("type") == "glazing"
            and e.get("place") in ("void", "window")} & pat
    if not held:
        return openings
    return [{k: v for k, v in o.items() if k != "pattern"}
            if o["id"] in held else o for o in openings]


def _void_pattern(o: dict, seg, z0: float, wall: dict | None) -> list:
    """A «Void» filled by its PATTERN (patternels.py, 29/11/2026 — Pro):
    the void's rectangle, the wall's thickness. None: nothing (as ever;
    the Lite builds a Pro file's one as an open void)."""
    if not o.get("pattern") or getattr(seg, "kind", "line") != "line":
        return []
    try:
        from . import patternels as PE
    except ImportError:
        return []
    rec = PE.rec_of(o)
    if rec is None or PE.void_fits(o):
        return []
    try:
        return PE.void_fill(rec, o, seg, z0, float((wall or {}).get("t",
                                                                  0.2)))
    except Exception:  # noqa: BLE001 — the void open, written down
        from . import compat as _C
        _C.log_error(f"pattern of «{o.get('name', '?')}»")
        return []


def _slab_pattern(s: dict, parts: list, top: float, plans) -> list | None:
    """A slab / a ceiling pierced by its PATTERN (patternels.py): its
    border solid round it, its openings and under the level's walls. None:
    built as ever (no pattern known, a block, joists, the Lite)."""
    try:
        from . import patternels as PE
    except ImportError:
        return None
    rec = PE.rec_of(s)
    if rec is None or PE.slab_fits(s):
        return None
    try:
        return PE.slab_fill(rec, parts, top - float(s["t"]), top,
                            under=walls_footprint(plans) if plans else None)
    except Exception:  # noqa: BLE001 — built whole, written down
        from . import compat as _C
        _C.log_error(f"pattern of «{s.get('name', '?')}»")
        return None


def pattern_piece(w: dict) -> dict:
    """The «opening» a wall's PATTERN is built as in ``wall_parts``'s list
    (patternwall.py, 28/11/2026): its own group, kind «pattern», the WALL's
    id — clicked, the Patterns library; deleted, the wall stays solid."""
    return {"id": w["id"], "wall": w["id"], "kind": "pattern",
            "name": f"Pattern · {w.get('name', '')}", "_pattern": 1}


def pattern_part(made) -> list | None:
    """The pattern's faces in a ``wall_parts`` result (None: none)."""
    if not made:
        return None
    return next((p for o, p in made[1] if o.get("_pattern")), None)


def layer_color(i: int) -> tuple:
    """The colour a wall's layer i is built with — the plain wall's, a
    hair apart, so ``materials.paint`` tells the layers apart."""
    return (0.88, 0.86, round(0.819 - 0.001 * i, 3), 1.0)


def layer_of_color(color) -> int | None:
    c = tuple(round(v, 3) for v in (color or ())[:3])
    for i in range(W.MAX_LAYERS):
        if c == layer_color(i)[:3]:
            return i
    return None


def layered_faces(w: dict, pieces, seg, ops, z0: float, b: float,
                  top: float, dropped: bool, shape=None,
                  wrap: bool = True) -> list:
    """A wall with layers: each layer its own solid (cut by the openings
    like the whole wall), coloured as its layer (``layer_color``). Where
    two layers meet ONE face stays — the inner layer's: the cuts and the
    plan show the line between them, and no two faces lie on each other.

    Its openings' own faces (jambs, head, sill) wear the FINISH of their
    side of the frame, as on site — the plaster turns into the reveal up
    to the window (2026-11-01, his photo: the core's colour showed in
    every window): outside the frame the outer layer's, inside it the
    inner one's; the layer the frame goes through is cut at it. The lines
    between them in the reveal are hidden (seams.reveal_edges).

    Its ENDS and its shape's CUT (a notch, a «C», a step: ``wrap``) wear
    the OUTER finish across the whole thickness (2026-11-24, his house in
    Twinmotion: a stripe per layer at every free end and cut edge) — no
    frame there to change it at, as a corner cap's end (corner_caps). Its
    foot and its top at full height keep a colour per layer. A framed
    wall's ends are its studs: as they were.

    A LIGHT-FRAMED core (framing.py, 2026-11-02): its studs, plates,
    headers and the insulation between — none of its faces against a
    finish (the finish keeps its own: an empty cavity shows the board).

    Its layers HIDDEN in the 3D (``_hide``, layerview.py — the eye): none
    of their faces, the others where they are; a joint the hidden one kept
    is kept by its visible neighbour (no hole), a reveal it lent its finish
    to wears the layer's own; a framed core's studs / insulation each on
    its own."""
    from . import framing as FR
    out = []
    bands = W.layer_bands(w)
    last = len(bands) - 1
    hide = set(w.get("_hide") or ())
    hid = LV.indexes(W.layers_of(w), hide)
    core = next((i for i, la in enumerate(W.layers_of(w))
                 if la["role"] == "core"), 0)
    fr = FR.frame_of(w)
    # the outer layer's side of the centre line (the frame's plane)
    outer = -1 if (bands[0][0] + bands[0][1]) / 2 < 0 else 1
    # (a joint whose finish is hidden: the studs' faces on it are seen)
    joints = [e for e, n in ((W.shared_edge(w, core), core - 1),
                             (W.shared_edge(w, core + 1), core + 1))
              if e is not None and n not in hid]
    for pc in pieces:
        lp = W.layer_pieces(w, pc)
        frames = {k: FR.faces(w, part, seg, ops, z0, b, top,
                              layer_color(i), dropped, joints)
                  for k, (i, part) in enumerate(lp)
                  if fr is not None and i == core}
        framed = bool(frames) and all(v is not None
                                      for v in frames.values())
        for k, (i, part) in enumerate(lp):
            if framed and k in frames:
                out += [f for f in frames[k]
                        if not f.get("on_joint")
                        and not any(_on_offset(f, seg, e) for e in joints)
                        and not (LV.FILL if FR.is_fill(f.get("color"))
                                 else LV.STUDS) in hide]
                continue
            if i in hid:                    # its eye off: not built
                continue
            if shape is not None:           # a SHAPED wall (F2): its shape
                raw = _shape_faces(part, seg, shape, split_c=0.0,
                                   joint_c=W.shared_edge(w, i), wrap=wrap)
            elif ops and seg.kind == "line":
                raw = wall_with_openings(part, seg, ops, z0, b, top, dropped,
                                         split_c=0.0,
                                         joint_c=W.shared_edge(w, i))
            elif ops:                   # a curved wall's pattern (P3 D1)
                raw = _arc_pierced(part, seg, ops, z0, b, top)
            else:
                raw = W.solid(part, b, top)
            edge = W.shared_edge(w, i + 1)          # the next layer keeps it
            if edge is not None and not (framed and i + 1 == core) \
                    and i + 1 not in hid:           # (…unless it is hidden)
                raw = [f for f in raw if not _on_offset(f, seg, edge)]
            mine = W.shared_edge(w, i)
            if mine is not None and not framed and 0 not in hid:
                # (the ends as a corner cap's: their lines hidden alone)
                rims = [(a, q) for f in raw
                        if isinstance(f, dict) and f.get("wrap")
                        for a, q in _edges(f)
                        if all(abs(seg.project((p[0], p[1]))[1] - mine)
                               < 1e-5 for p in (a, q))]
                raw = [g for f in raw for g in (
                    _joint_back(f, rims) if rims and _on_offset(f, seg, mine)
                    else [f])]
            for f in raw:
                side = f.get("reveal") if isinstance(f, dict) else None
                if not framed and _goes_round(f, seg):
                    side = outer                # the finish goes round it
                    f = dict(f if isinstance(f, dict)
                             else {"loop": f, "holes": []}, wrapped=True)
                j = i if side is None else (0 if side == outer else last)
                if j in hid:
                    j = i
                if isinstance(f, dict) and "wrap" in f:
                    f = {k: v for k, v in f.items() if k != "wrap"}
                out += _faces([f], layer_color(j))
    return out


def _edges(face) -> list:
    loop = face["loop"] if isinstance(face, dict) else face
    return list(zip(loop, list(loop[1:]) + [loop[0]]))


def _goes_round(face, seg) -> bool:
    """A face the outer finish goes round: an end, a shape's cut (an
    opening's reveal has its own rule)."""
    if isinstance(face, dict):
        if face.get("reveal"):
            return False
        if face.get("wrap"):
            return True
    return _is_end(face, seg)


def _joint_back(face, rims: list) -> list:
    """A layer joint's face kept JOINT_GAP back from the edges where the
    finish goes round (``rims``: its shape's cut's) — seen edge-on there
    it drew a thin line of the core's colour (as at an opening: 2026-11-01)
    — its edges along them listed hidden (``"joint"``)."""
    from shapely.geometry import LineString, Point, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    rec = dict(face) if isinstance(face, dict) else {"loop": face,
                                                     "holes": []}
    loop = rec["loop"]
    o = loop[0]
    far = max(loop, key=lambda p: math.hypot(p[0] - o[0], p[1] - o[1]))
    n = math.hypot(far[0] - o[0], far[1] - o[1])
    if n < 1e-6:
        return [face]
    d = ((far[0] - o[0]) / n, (far[1] - o[1]) / n)

    def flat(p):
        return ((p[0] - o[0]) * d[0] + (p[1] - o[1]) * d[1], p[2])

    def up(q):
        return (o[0] + d[0] * q[0], o[1] + d[1] * q[0], q[1])
    poly = Polygon([flat(p) for p in loop],
                   [[flat(p) for p in h] for h in rec.get("holes") or ()])
    if not poly.is_valid:
        return [face]
    # (the rims on THIS face's plane: a curved wall's other facets' aside)
    mine = [LineString([flat(a), flat(q)]) for a, q in rims
            if all(math.hypot(up(flat(p))[0] - p[0], up(flat(p))[1] - p[1])
                   < 1e-5 for p in (a, q)) and math.dist(a, q) > 1e-6]
    mine = [x for x in mine if x.distance(poly) < 1e-6]
    if not mine:
        return [face]
    sign = 1.0 if poly.exterior.is_ccw else -1.0
    wide = unary_union([x.buffer(JOINT_GAP, cap_style=3, join_style=2)
                        for x in mine])
    out = []
    for g in W._polys(poly.difference(wide)):
        g = orient(g, sign)
        rings = [list(g.exterior.coords)] + [list(r.coords)
                                             for r in g.interiors]
        hide = [(up(a), up(q)) for r in rings for a, q in zip(r, r[1:])
                if wide.boundary.distance(Point(
                    (a[0] + q[0]) / 2, (a[1] + q[1]) / 2)) < 1e-6]
        out.append(dict(rec, loop=[up(q) for q in rings[0][:-1]],
                        holes=[[up(q) for q in r[:-1]] for r in rings[1:]],
                        joint=list(rec.get("joint") or []) + hide))
    return out


def _is_end(face, seg) -> bool:
    """An upright face ACROSS the wall (a free end, a mitre): its corners
    at different offsets from the centre."""
    loop = face["loop"] if isinstance(face, dict) else face
    zs = [p[2] for p in loop]
    if max(zs) - min(zs) < 1e-6:                # its foot, its top
        return False
    if len({(round(p[0], 5), round(p[1], 5)) for p in loop}) > 2:
        return False                            # not upright, or a long one
    off = [seg.project((p[0], p[1]))[1] for p in loop]
    return max(off) - min(off) > 1e-4


def old_ends(doc: dict, elevations, have: set, done: set) -> set:
    """The walls standing in the scene (``have``) built before the finish
    went round their ends and cuts (2026-11-24; ``done``: the ones built
    since) — a file of an older version."""
    from . import framing as FR
    ask = {w["id"] for w in doc.get("walls") or ()
           if w["id"] in have and w["id"] not in done and not w.get("cw")
           and len(W.layers_of(w)) > 1 and FR.frame_of(w) is None
           and not W.is_closed(w)}
    if not ask:
        return ask
    return {e["id"] for e in build(doc, elevations, only=ask)
            if e["kind"] == "wall" and e["id"] in ask
            and any(isinstance(f, dict) and f.get("wrapped")
                    for f in e["faces"])}


def _wrapped_top(faces: list) -> list:
    """A clad wall with layers cut under its SHAPE (a top of the Shape
    tab's): the cut's faces — every one facing up but the flat top at full
    height — in the outer finish too (``layered_faces``)."""
    hi = max((p[2] for f in faces if isinstance(f, dict)
              for p in f["loop"]), default=0.0)
    out = []
    for f in faces:
        i = layer_of_color(f.get("color")) if isinstance(f, dict) else None
        if i:
            pl = W._plane_of(f["loop"])
            if pl is not None and pl[0][2] > 1e-4 and not all(
                    abs(p[2] - hi) < 1e-5 for p in f["loop"]):
                f = dict(f, color=layer_color(0), wrapped=True)
        out.append(f)
    return out


def _on_offset(face, seg, off: float) -> bool:
    """Every corner of a face on the line ``off`` from the centre."""
    loop = face["loop"] if isinstance(face, dict) else face
    return bool(loop) and all(
        abs(seg.project((p[0], p[1]))[1] - off) < 1e-5 for p in loop)


#: the last levels' wall plans read by ``wall_bay`` / ``bay_faces``
_PLANS_SEEN: list = []


def _level_plans(mine: list) -> dict:
    """``W.plan(mine)`` — kept for the same walls (their repr): an
    opening's grip asked for its bay at every step of a drag, the level's
    corners worked out twice a step, ~450 ms on his corporate building
    (09/12/2026, PLANO_TEMPO_REAL.md). Its callers only read it."""
    key = repr(mine)
    for k, plans in _PLANS_SEEN:
        if k == key:
            return plans
    plans = W.plan(mine)
    _PLANS_SEEN.insert(0, (key, plans))
    del _PLANS_SEEN[4:]
    return plans


def wall_bay(doc: dict, wall: dict, pos: float,
             face: float | None = None) -> tuple:
    """(s0, s1) along a straight wall: the stretch of its FACE an opening
    at ``pos`` stands in — between the walls that meet or cross it (its
    room's wall, corner face to corner face), not its whole drawn line
    (his test, 2026-10-10: a door «centred» on a wall running past two
    rooms). ``face`` (±1): that face instead of its inside one (the
    placing dimensions read the side the cursor is on — 2026-10-25)."""
    seg = W.drawn(wall)
    L = seg.L
    try:
        from shapely.geometry import LineString, Polygon
        from shapely.ops import unary_union
        mine = [x for x in doc["walls"] if x["level"] == wall["level"]]
        plans = _level_plans(mine)
        others = [Polygon(pc["outer"]).buffer(0.002)
                  for wid, pcs in plans.items() if wid != wall["id"]
                  for pc in pcs]
        # read 5 mm off its INSIDE face, in the room: the walls meeting it
        # cover that line from their faces (a partition stops on the face;
        # on the axis a mitred corner ends at the axis)
        side = -1.0 if float(wall.get("side", 1)) < 0 else 1.0
        if face is not None:
            side = -1.0 if face < 0 else 1.0
        c = W.centre(wall).offset(side * (float(wall["t"]) / 2 + 0.005))
        line = LineString([c.p0, c.p1])
        free = line.difference(unary_union(others)) if others else line
        best = None
        for part in getattr(free, "geoms", [free]):
            if part.is_empty:
                continue
            ss = sorted((p[0] - c.p0[0]) * c.u[0] + (p[1] - c.p0[1]) * c.u[1]
                        for p in part.coords)
            s0, s1 = ss[0], ss[-1]
            if s0 - 1e-6 <= pos <= s1 + 1e-6:
                return (max(s0, 0.0), min(s1, L))
            d = min(abs(pos - s0), abs(pos - s1))
            if best is None or d < best[0]:
                best = (d, (max(s0, 0.0), min(s1, L)))
        if best is not None:
            return best[1]
    except Exception:  # noqa: BLE001 — no faces read: the whole wall
        pass
    return (0.0, L)


def bay_faces(doc: dict, wall: dict, pos: float) -> tuple:
    """(f0, f1, met0, met1): ``wall_bay``'s stretch with its ends EXACT —
    on the faces of the walls met there (``wall_bay`` reads them 2 mm in,
    its polygons grown to close hairline gaps) — and whether a wall is met
    at each end (False: the wall runs free there, its end in the open)."""
    seg = W.drawn(wall)
    L = seg.L
    b0, b1 = wall_bay(doc, wall, pos)
    met0, met1 = b0 > 1e-6, b1 < L - 1e-6
    f0, f1 = b0, b1
    if not (met0 or met1):
        return f0, f1, met0, met1
    try:
        from shapely.geometry import LineString, Polygon
        from shapely.ops import unary_union
        mine = [x for x in doc["walls"] if x["level"] == wall["level"]]
        plans = _level_plans(mine)
        raw = [Polygon(pc["outer"])
               for wid, pcs in plans.items() if wid != wall["id"]
               for pc in pcs]
        side = -1.0 if float(wall.get("side", 1)) < 0 else 1.0
        c = W.centre(wall).offset(side * (float(wall["t"]) / 2 + 0.005))
        line = LineString([c.p0, c.p1])
        free = line.difference(unary_union(raw)) if raw else line
        for part in getattr(free, "geoms", [free]):
            if part.is_empty:
                continue
            ss = sorted((p[0] - c.p0[0]) * c.u[0] + (p[1] - c.p0[1]) * c.u[1]
                        for p in part.coords)
            s0, s1 = ss[0], ss[-1]
            if not s0 - 1e-6 <= (b0 + b1) / 2 <= s1 + 1e-6:
                continue
            # the same stretch, its ends a hair farther out: the faces
            if met0 and 0.0 <= b0 - s0 < 0.01:
                f0 = max(s0, 0.0)
            if met1 and 0.0 <= s1 - b1 < 0.01:
                f1 = min(s1, L)
            break
    except Exception:  # noqa: BLE001 — not read: wall_bay's, 2 mm in
        pass
    return f0, f1, met0, met1


def opening_span(doc: dict, wall: dict, pos: float) -> tuple:
    """(lo, hi) along a straight wall: where an opening at ``pos`` may
    reach — its bay (``wall_bay``): up to the FACE of a wall met at an end
    (Jhonatan #116, 2026-11-23: a window as wide as the room, face to face
    — 5 cm stayed at each corner), END_GAP inside a free end. Never nearer
    a drawn end than ``opening_room`` (the build) lets it: what this gives,
    the build takes. (0.15.0, Marko #49: off the corner's FACE, not off the
    drawn line's end — a wall drawn on its outer face has its corner 20 cm
    in, and a door slid into the other wall.)"""
    f0, f1, met0, met1 = bay_faces(doc, wall, pos)
    L = W.drawn(wall).L
    g0, g1 = end_gaps(wall)            # (W.REACH: filled by wall_bay's plan)
    lo = f0 if met0 else f0 + END_GAP
    hi = f1 if met1 else f1 - END_GAP
    return (max(lo, g0), min(hi, L - g1))


def opening_live(doc: dict, elevations, o: dict, openings=None):
    """An opening's faces as ``build`` makes them — in its wall, with its
    wall's top (a shopfront's shutter box and sign stay under it) and cut
    down if too tall (``fitted``). A size bar / a grip dragged used to draw
    it without them: it rose past the floor above, then dropped back when
    let go (his screen, 2026-10-15). ``openings``: the doc's, ``o`` in its
    place."""
    ops = [x for x in (openings if openings is not None
                       else doc.get("openings") or []) if x["id"] != o["id"]]
    made = wall_live(doc, elevations, o["wall"], ops + [o])
    if not made:
        return []
    return next((parts for op, parts in made[1] if op["id"] == o["id"]
                 and not op.get("_pattern")), [])


def wall_live(doc: dict, elevations, wall_id: str, openings: list):
    """``wall_parts`` of one wall with these openings (a bar dragged)."""
    return walls_live(doc, elevations, [wall_id], openings).get(wall_id)


def walls_live(doc: dict, elevations, wall_ids, openings: list,
               cache: dict | None = None, near=None,
               drops_cache: dict | None = None) -> dict:
    """{wall id: ``wall_parts``} of several walls — the joins, the drops
    and the ramps read ONCE per level (a grip dragged: three walls each
    reading them made a step 150 ms, his model, 2026-10-12). ``cache``: a
    dict kept through one drag of a door's / window's bar — the level's
    joins and drops (20 ms of 61 walls) read once, while its walls and
    slabs stay as they are (0.15.0, C2). ``near``: the walls (ids) that
    can touch ``wall_ids`` — the level read with them alone (its joins,
    drops and frames: ~330 ms of 119 walls on his corporate building at
    every change of a wall's window; tempo real item 3, 11/12/2026).
    Its DROPS (an outside wall through its slab) are the whole level's — a
    wall is «outside» by the level's contour: with ``drops_cache`` (a dict
    kept while the window is open) read once from all its walls, and again
    if a wall's Base changes."""
    if near is not None and drops_cache is None:
        drops_cache = {}                # (right, if not quick: all read)
    # (a framed wall at a pitched roof's gable end: up to the roof)
    doc = with_roof_tops(doc, elevations, wall_ids)
    info = levels_info(doc, elevations)
    openings = grid_wins(openings, doc.get("structure") or [])
    want = set(wall_ids)
    out = {}
    runs = None
    cuts = None
    for lid in {x["level"] for x in doc["walls"] if x["id"] in want}:
        if lid not in info:
            continue
        li = info[lid]
        mine = [x for x in doc["walls"] if x["level"] == lid
                and (near is None or x["id"] in near or x["id"] in want)]
        slabs = [e for e in doc.get("structure") or []
                 if e.get("type") == "slab" and e["level"] == lid
                 and not e.get("block") and not e.get("ceiling")]
        if cuts is None:
            cuts = flight_cuts(doc, elevations)
        opened = slab_openings(doc.get("structure") or [], lid, cuts)
        beams = [e for e in doc.get("structure") or []
                 if e.get("type") == "beam" and e["level"] == lid]
        sig = (repr(mine), repr(slabs), li["slab"], li["z0"], repr(opened),
               repr(beams))
        got = cache.get(lid) if cache is not None else None
        if got is not None and got[0] == sig:
            plans, drops, caps, fix = got[1], got[2], got[3], got[4]
        else:
            plans, found = W.corners(mine)
            if near is not None and drops_cache is not None:
                key = (lid, tuple(sorted(
                    (x["id"], repr(x.get("base"))) for x in mine
                    if x["id"] in want)))
                if key not in drops_cache:
                    every = [x for x in doc["walls"] if x["level"] == lid]
                    drops_cache[key] = wall_drops(
                        _drop_walls(every), W.corners(every)[0], slabs,
                        li["slab"], _depth_under(doc, info, lid), opened,
                        _has_below(info, lid))
                drops = drops_cache[key]
            else:
                drops = wall_drops(_drop_walls(mine), plans, slabs,
                                   li["slab"], _depth_under(doc, info, lid),
                                   opened, _has_below(info, lid))
            caps = CC.caps(mine, plans, found, li["z0"], li["under"])
            fix = frame_marks(doc, lid, mine, plans)     # (4a)
            if cache is not None:
                cache[lid] = (sig, plans, drops, caps, fix)
        if runs is None:
            runs = ramp_runs(doc, elevations)
        grid_ctx = {}
        # (its corner windows, as ``build`` — cornerwin.py)
        lv_ops, turn = _corners_marked(openings, mine,
                                       W.corners(mine)[1] if any(
                                           o.get("corner") for o in openings)
                                       else [])
        lv_ops = _aired(lv_ops, mine, plans)
        for w in mine:
            if w["id"] in want:
                if w["id"] in fix:
                    w = dict(w, _fix=fix[w["id"]])
                w = _grid_marked(doc, w, lid, li["z0"], li, grid_ctx, info)
                if w["id"] in turn:
                    w = dict(w, _corner_holes=turn[w["id"]])
                if w["id"] in getattr(drops, "core", ()):
                    w = dict(w, _core=1)     # (its doors to its foot: #122)
                # (its layers hidden in the 3D — layerview.py)
                out[w["id"]] = wall_parts(LV.mark(doc, "wall", w),
                                          plans.get(w["id"]), lv_ops,
                                          li["z0"], li["under"],
                                          drops.get(w["id"], 0.0), runs,
                                          caps.get(w["id"], ()))
    return out


def elements_live(doc: dict, elevations, ids, direct: bool = True) -> dict:
    """{id: faces} of these columns / beams / slabs, as ``build`` makes
    them — built from their levels only (a grip dragged). The walls are
    read only when a slab is in it (they trim it); no openings.
    ``direct`` (curtains alone): their faces as ``build`` makes them, from
    what it hands them — not through it (False: through it, the tests')."""
    want = set(ids)
    st = doc.get("structure") or []
    mine = [e for e in st if e["id"] in want]
    lids = {e["level"] for e in mine}
    # (a low wall too: its open ends stop at the walls' faces; a roof: its
    # gable ends fill the walls up to it)
    slabs = any(e["type"] in ("slab", "guard", "roof") for e in mine)
    # (a glass grid in an Opening: its opening and wall)
    # (a profile too: a room's walls are its path, its doors cut it)
    # (a feature ceiling: its room's walls, the ceilings over it)
    glaz = any(e["type"] in ("glazing", "profile", "copy", "drapery",
                             "fceiling")
               for e in mine)
    # every SLAB stays in: the level above's slab sets where a column «to
    # the slab» stops (levels_info) — without it the live column jumped up
    # and down while a face was dragged (his screen, 2026-10-12)
    # (a curtain: every column, every ceiling of its level too — they are
    # in «lids»)
    sub = dict(doc, structure=[e for e in st if e["level"] in lids
                               or e.get("type") in ("ramp", "stair", "slab")],
               walls=[w for w in doc.get("walls") or []
                      if (slabs or glaz) and w["level"] in lids],
               openings=list(doc.get("openings") or []) if glaz else [])
    out: dict = {}
    if direct and mine and all(e["type"] == "drapery" for e in mine):
        # CURTAINS alone (a grip dragged — tempo real 18/12/2026: ~110 ms a
        # step on a 9 m curtain): ``build`` hands a curtain the document as
        # built (``with_roof_tops``) and its levels, nothing else — its
        # level's walls' joins, drops and foundations were worked out at
        # every step for nothing (~15 ms)
        from . import interior as IN
        d2 = with_roof_tops(sub, elevations)
        info = levels_info(d2, elevations)
        for e in d2.get("structure") or []:
            if e["id"] in want and e["level"] in info \
                    and why_not(e) is None:
                faces = list(IN.faces(e, d2, info))
                if faces:                # (``build`` leaves out a bare one)
                    out[e["id"]] = out.get(e["id"], []) + faces
        return out
    for e in build(sub, elevations, only=want):
        # (a layered slab's floors, one per room, go with it)
        if e["id"] in want and e.get("kind") != "wall":
            out[e["id"]] = out.get(e["id"], []) + list(e["faces"])
    return out


def _corners_marked(openings: list, mine: list, found: list) -> tuple:
    """(the openings as built — a corner window turning, or straight where
    it can't —, {wall id: its corner windows' holes}). No corner window:
    the very same list, nothing marked (cornerwin.py)."""
    if not any(o.get("corner") for o in openings):
        return openings, {}
    from . import cornerwin as CW
    got, holes = CW.resolve(mine, found, openings)
    if not got:
        return openings, {}
    return [got.get(o["id"], o) for o in openings], holes


def _aired(openings: list, mine: list, plans: dict) -> list:
    """The openings of these walls with their OUTSIDE read off the level
    (trim.aired) — the others, and one with nothing to turn: as they are."""
    from . import trim as TR
    return TR.aired(openings, mine, plans)


def old_sills(doc: dict, have: set, done: set) -> set:
    """The doors and windows standing in the scene (``have``) whose stone
    sill / trim was built on the wall's outside before it went to the OPEN
    AIR's face (24/11/2026; ``done``: the ones built since)."""
    out = set()
    for lv in doc.get("levels") or ():
        mine = [w for w in doc.get("walls") or () if w["level"] == lv["id"]]
        ids = {w["id"] for w in mine}
        ops = [o for o in doc.get("openings") or () if o["wall"] in ids
               and o["id"] in have and o["id"] not in done
               and (o.get("sill_k") == "stone"
                    or o.get("trim", "none") == "out")]
        if ops:
            out |= {o["id"] for o in _aired(ops, mine, W.plan(mine))
                    if o.get("_turned")}
    return out


def frame_marks(doc: dict, lid: str, mine: list, plans: dict) -> dict:
    """{wall id: [(s0, s1)]}: the studs of its own each framed wall of the
    level ``lid`` gets where a wall meets it in a T or a beam's end bears
    on it (framing.marks — PLANO_ESTRUTURA_LEVE_FASE4 4a). The 3D, the
    quantities and the sheets all read it, so they show the same studs."""
    from . import framing as FR
    if not any(FR.frame_of(w) is not None for w in mine):
        return {}
    beams = [e for e in doc.get("structure") or []
             if e.get("level") == lid and e.get("type") == "beam"
             and why_not(e) is None]
    try:
        return FR.marks(mine, plans, beams)
    except Exception:  # noqa: BLE001 — the frame as before, never a crash
        return {}


def _sill_on_masonry(walls: list, mine: list, plans: dict, order: list,
                     lid: str) -> set:
    """The wood-framed walls of a level whose BOTTOM PLATE lies on concrete
    or masonry (PLANO_PISOS_BARROTES D8 — a sill plate, pressure-treated):
    none of the walls of the level under them framed where they stand (a
    slab on the ground, a block stem wall, a concrete wall); over a framed
    wall the plate is a plain one."""
    from . import framing as FR
    wood = [w for w in mine if (FR.frame_of(w) or {}).get("kind") == "wood"]
    if not wood:
        return set()
    i = order.index(lid) if lid in order else 0
    under = [w for w in walls if i > 0 and w["level"] == order[i - 1]
             and FR.frame_of(w) is not None]
    if not under:
        return {w["id"] for w in wood}
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        below = unary_union([Polygon(pc["outer"]).buffer(0)
                             for pcs in W.plan(under).values() for pc in pcs])
        out = set()
        for w in wood:
            g = unary_union([Polygon(pc["outer"]).buffer(0)
                             for pc in plans.get(w["id"]) or ()])
            if g.is_empty or g.intersection(below).area < 0.5 * g.area:
                out.add(w["id"])
        return out
    except Exception:  # noqa: BLE001 — plain plates, as before
        return set()


def build(doc: dict, elevations, only: set | None = None) -> list[dict]:
    """[{"kind", "id", "name", "level", "faces"}] for every wall and
    structural element of the building, at its true heights. ``only``:
    just these elements' faces — the rest read as context, never built
    (a library bar dragged: its level's walls with their openings were
    built and thrown away at each step — 0.1 s for a glass grid, a low
    wall; 0.15.0, C2)."""

    def skip(e) -> bool:
        return only is not None and e["id"] not in only
    src = doc                         # (as given: founded_now's, at the end)
    # (a framed wall at a pitched roof's gable end: up to the roof)
    doc = with_roof_tops(doc, elevations)
    if doc.get("pattern_types"):     # HIS patterns (P2): the project's
        try:
            from . import patterns as _PT
            _PT.add_user(doc["pattern_types"])
        except ImportError:          # (a Lite built without them)
            pass
    info = levels_info(doc, elevations)
    out = []
    walls = doc.get("walls") or []
    struct = doc.get("structure") or []
    openings = grid_wins(doc.get("openings") or [], struct)
    ramp_cuts = flight_cuts(doc, elevations)
    order = [lv["id"] for lv in doc["levels"]]
    above = {a: b for a, b in zip(order, order[1:])}   # level → next one up
    floors = [v["z0"] for v in info.values()]           # every floor's z
    runs = ramp_runs(doc, elevations)          # what walls give way to
    # ``only``: a level with none of them is not gone through at all — its
    # walls' joins (W.corners) were worked out for nothing, ~0.15 s on his
    # corporate building at a beam's Apply (fastcommit.py, 18/11/2026)
    busy = None if only is None else (
        {w["level"] for w in walls if w["id"] in only}
        | {e["level"] for e in struct if e["id"] in only})
    for lid, li in info.items():
        if busy is not None and lid not in busy:
            continue
        z0, under = li["z0"], li["under"]
        # walls — cut by their openings
        mine = [w for w in walls if w["level"] == lid]
        plans, found = W.corners(mine)
        # (an L of two heights: the higher wall goes on over the corner)
        caps = CC.caps(mine, plans, found, z0, under)
        # (its floor slabs: a block or a ceiling is none)
        lv_slabs = [e for e in struct if e["level"] == lid
                    and e["type"] == "slab" and why_not(e) is None
                    and not e.get("block") and not e.get("ceiling")]
        opened = slab_openings(struct, lid, ramp_cuts)
        # (a grid wall «between» stands on its floor: never one of them)
        dmine = _drop_walls(mine)
        drops = wall_drops(dmine, plans, lv_slabs, li["slab"],
                           _depth_under(doc, info, lid), opened,
                           _has_below(info, lid))
        # (a wall standing on a layered slab's core goes down through the
        # finishes only: no slot through the slab for it)
        # (Drazen #105: by the slab under each wall, not the level's deepest)
        through = {wid for wid, d in drops.items()
                   if d > 1e-6 and wid not in getattr(drops, "core", ())}
        _ids, cutter, foot = outside_walls(dmine, plans) if through \
            else (None, None, None)
        grid_ctx = {}                  # (a grid wall's columns and beams)
        # a partition going down through its slab (``wall_drops``): the slab
        # gives way under it, as under an outside wall (its foot never in
        # the plane of the slab's underside)
        inner = [wid for wid in through if wid not in (_ids or ())]
        if inner:
            from shapely.geometry import Polygon
            from shapely.ops import unary_union
            try:
                slot = unary_union([Polygon(pc["outer"]).buffer(
                                        0.002, join_style=2)
                                    for wid in inner
                                    for pc in plans.get(wid, ())])
                cutter = slot if cutter is None or cutter.is_empty \
                    else unary_union([cutter, slot])
            except Exception:  # noqa: BLE001 — the slab whole, as before
                pass
        sill = _sill_on_masonry(walls, mine, plans, order, lid)
        # a RAISED FLOOR's foundation walls under its outside walls (#32 —
        # raised.py, the Pro's): {wall id: (bottom, top)}
        fdn = _foundations(doc, info, lid, mine, plans, drops, struct)
        FOUNDED.difference_update(w["id"] for w in mine)
        FOUNDED.update(fdn)
        _FD_SEEN[0] = _FD_PARTS[0] = None     # (founded_now reads again)
        # its CORNER windows (cornerwin.py): turning where they can — each
        # of the two walls marked with the hole it gets
        lv_ops, turn = _corners_marked(openings, mine, found)
        lv_ops = _aired(lv_ops, mine, plans)
        # (T / beam studs, 4a — only when one of its framed walls is built:
        # a guard / a glass grid dragged builds none of them)
        fix = frame_marks(doc, lid, mine, plans) if any(
            not skip(w) and w.get("frame") for w in mine) else {}
        for w in mine:
            if skip(w):
                continue
            if w["id"] in sill:              # (its bottom plate treated, D8)
                w = dict(w, _treated=True)
            if w["id"] in fix:
                w = dict(w, _fix=fix[w["id"]])
            w = _grid_marked(doc, w, lid, z0, li, grid_ctx, info)
            if w["id"] in turn:
                w = dict(w, _corner_holes=turn[w["id"]])
            if w["id"] in getattr(drops, "core", ()):
                w = dict(w, _core=1)     # (its doors to its foot: #122)
            # (its layers hidden in the 3D: the eye — layerview.py)
            made = wall_parts(LV.mark(doc, "wall", w), plans.get(w["id"]),
                              lv_ops, z0, under,
                              drops.get(w["id"], 0.0), runs,
                              caps.get(w["id"], ()))
            if made is None:
                continue
            faces, ops = made
            if w["id"] in fdn:            # (#32: its foundation under it)
                faces = with_foundation(
                    faces, plans.get(w["id"]), fdn[w["id"]],
                    z0 + float(w.get("base", 0.0) or 0.0)
                    - drops.get(w["id"], 0.0))
            pat = None
            for o, parts in ops:
                if o.get("_pattern"):      # its pattern: after the wall
                    pat = (o, parts)
                    continue
                out.append({"kind": "opening", "id": o["id"],
                            "name": o["name"], "level": lid,
                            "okind": o["kind"], "faces": parts,
                            **({"turned": 1} if o.get("_turned") else {})})
            out.append({"kind": "wall", "id": w["id"], "name": w["name"],
                        "level": lid, "faces": faces})
            if pat is not None:
                # (a group of its own with the wall's id: hidden, shown,
                # levelled and rebuilt with it — clicked on its own)
                out.append({"kind": "pattern", "id": w["id"],
                            "name": pat[0]["name"], "level": lid,
                            "faces": pat[1]})
        els = [e for e in struct if e["level"] == lid and why_not(e) is None]
        # columns
        cregs = None                   # (its roofs' tops: once, if asked)
        for c in (e for e in els if e["type"] == "column" and not skip(e)):
            rf = None
            if c.get("on") == "roof":
                if cregs is None:
                    cregs = roof_regions(doc, lid, z0, under, mine)
                rf = column_on_roof(doc, info, lid, c, cregs)
            bot, top = column_span(doc, info, lid, c, floors, cregs)
            sh = FIT_SHRINK if c.get("fit") else SHRINK
            piece = {"outer": _ccw(column_outline(c, sh)),
                     "holes": column_holes(c)}
            if top - bot < 0.05:
                continue
            if rf is not None:
                # STANDING ON THE ROOF (R5, 07/12/2026): built from under
                # the roof's lowest point under it, then cut along the
                # roof's top (its base over it; 1 mm at the least)
                from . import onroof as OR
                lift = max(float(c.get("base", 0.0)), OR.GAP)
                low = min(bot, rf[1] + lift) - 0.05
                faces = OR.footed(_column_faces(c, piece, low, top), rf[2],
                                  lift)
            else:
                faces = _column_faces(c, piece, bot, top)
            out.append(dict(_el(c, lid, faces),
                            inwall=in_one_wall(c, mine)))
        # beams: joined among themselves like walls
        beams = [e for e in els if e["type"] == "beam"]
        bplans = W.plan([as_wall(e, shrink=FIT_SHRINK if e.get("fit")
                                 else SHRINK) for e in beams])
        # a beam runs IN the slab over it: where that slab is opened (an
        # opening drawn in it, a ramp's or a stair's way through), the beam
        # is cut too (his project, 2026-10-09: the street ramp under the
        # ring of beams — «where the slab opens, the beam opens»)
        cuts = slab_openings(struct, above.get(lid), ramp_cuts)
        for e in beams:
            if skip(e):              # (joined with all of them, above)
                continue
            # its height INCLUDES the slab over it: its top flush with the
            # slab's top, 1 mm down, hidden in it (a customer's catch,
            # 2026-10-06 — it hung whole under the slab: 60 + 20 read 80)
            # 1 cm under the floor above — at 1 mm its top edges showed
            # through the slab's top (his screen, 2026-10-09: the host draws
            # edges with a depth offset; FIT_SHRINK's lesson); its bottom
            # stays where its height puts it. At a height of its OWN: its
            # top there, no slab over it to run in (nor its openings)
            own = beam_own(e)
            nominal = beam_top(e, z0, li)
            top = nominal - (SHRINK if own else TOP_GAP)
            bot = nominal - float(e["h"]) + SHRINK
            pieces = bplans.get(e["id"], ())
            if cuts and not own:
                pieces = cut_pieces(pieces, cuts)
            # a ramp going THROUGH it (not through the slab): cut too
            if own and BS.is_sloped(e):
                # INCLINED (the shape editor, phase 2): its top from end A's
                # to end B's along it, its depth plumb under it (a ramp
                # through it: not cut — its run is under the slope)
                zb = z0 + float(e["ztb"]) - SHRINK
            else:
                zb = top
                through = beam_ramp_cuts(pieces, runs, bot, top)
                if through:
                    pieces = cut_pieces(pieces, through)
            if BS.is_shaped(e):
                # its section (L, inverted T, I), its shape from the side
                # (haunch, notch, arched soffit), inclined: beamshape.py
                out.append(dict(_el(e, lid, BS.faces(
                    e, list(pieces), top, zb, top - bot)),
                    inwall=in_one_wall(e, mine)))
                continue
            out.append(dict(_el(e, lid, [f for pc in pieces
                                         for f in W.solid(pc, bot, top)]),
                            inwall=in_one_wall(e, mine)))
        # slabs
        wallfoot = None                # the level's walls in plan (layers)
        for s in (e for e in els if e["type"] == "slab" and not skip(e)):
            top = z0 + slab_top(s)
            piece = {"outer": _ccw([tuple(p) for p in s["corners"]]),
                     # openings wound the other way round
                     "holes": [list(reversed(_ccw([tuple(p) for p in h])))
                               for h in s.get("holes") or []]}
            parts = [piece]
            # (a ceiling is no floor: a stair arriving on this level opens its
            # floor, not the ceiling high above it — the ep 23 house, 06/11)
            if ramp_cuts.get(lid) and not s.get("ceiling"):
                from . import ramps as R
                cut = R.cut_slab(piece["outer"], piece["holes"],
                                 ramp_cuts[lid])
                if cut is not None:
                    parts = cut
            if cutter is not None:
                # SIDE BY SIDE (his balconies, 2026-10-12): it gives way
                # under the outside walls wherever it ends there — only
                # where it runs on OUT (a balcony) does it go on whole under
                # them (else a slot would cut it in two)
                from shapely.geometry import Polygon
                cut = cutter
                try:
                    spill = Polygon(piece["outer"]).buffer(0).difference(
                        foot.buffer(0.003))
                    if spill.area > 1e-4:
                        reach = max((float(w["t"]) for w in mine),
                                    default=0.2) + 0.10
                        cut = cutter.difference(spill.buffer(reach))
                except Exception:  # noqa: BLE001
                    cut = None
                if cut is not None and not cut.is_empty:
                    parts = trim_slab(parts, cut)
            if s.get("pattern"):
                # PIERCED by its pattern (patternels.py, 29/11/2026 — Pro):
                # one solid, its layers / room floors not split
                made = _slab_pattern(s, parts, top, plans)
                if made is not None:
                    out.append(_el(s, lid, made))
                    continue
            if len(slab_layers(s)) > 1 or slab_frame(s) is not None:
                if wallfoot is None:
                    wallfoot = walls_footprint(plans)
                    rooms = level_rooms(doc, lid)
                    # its DOORS (Irwan #122, 28/11/2026): the floor's
                    # finishes run on under them, each room's to the
                    # wall's centre line
                    ways = doorways(mine, plans, lv_ops,
                                    getattr(drops, "core", ()))
                    if ways and wallfoot is not None:
                        from shapely.ops import unary_union
                        try:
                            wallfoot = wallfoot.difference(
                                unary_union([d for d, _t in ways]))
                            rooms = rooms_through(rooms, ways)
                        except Exception:  # noqa: BLE001 — as before
                            pass
                # its JOISTS inside the outside walls that go down through
                # it (PLANO_PISOS_BARROTES D5 — the rim at their inner face)
                rimcut = _outside_cut(mine, plans, drops) \
                    if slab_frame(s) is not None else None
                # (its rooms' floors: their own name — «floors» is every
                # level's height, the next levels' columns stop under it;
                # a layered slab took it over: the next column crashed the
                # build, or lost its 1 cm under the slab, 11/12/2026)
                main, room_floors = slab_layered_faces(
                    LV.mark(doc, "slab", s), parts, top, wallfoot, rooms,
                    rimcut)
                out.append(_el(s, lid, main))
                # each room's floor its own piece: «Floor · Kitchen», its
                # own material (materials.py, kind «floor»). A group of the
                # SLAB (its id: hidden, shown, levelled with it) that knows
                # its room («floor»)
                for room, faces in room_floors:
                    out.append(dict(_el(s, lid, faces),
                                    name=f"Floor · {room['name']}",
                                    floor=floor_id(s["id"], room)))
                continue
            if s.get("zc") and len(s["zc"]) == len(s["corners"]) \
                    and not piece["holes"] and parts == [piece]:
                # a BLOCK with its corners up / down: its top tilted
                out.append(_el(s, lid, W.tilted_solid(
                    [tuple(p) for p in s["corners"]], top - float(s["t"]),
                    top, s["zc"])))
                continue
            out.append(_el(s, lid, [f for pc in parts for f in W.solid(
                pc, top - float(s["t"]), top)]))
        # footings: under the slab of their level
        ftop = z0 - li["slab"]
        pads = [e for e in els if e["type"] == "footing"
                and e.get("kind") == "pad" and not skip(e)]
        def foot_top(f):
            """In a pit deeper than the floor: its top on the pit's floor
            (which is DRAWN 1 cm lower — terrain.PIT_DRAW_DROP — so the two
            never share a plane). A row's footing under its grade beam
            (colrows, PLANO D): its own top, ``zt`` over the floor."""
            if f.get("zt") is not None:
                return z0 + float(f["zt"])
            g = footing_ground(doc, info, lid, f)
            return ftop if g is None else min(ftop, g)

        for f in pads:
            piece = {"outer": _ccw(pad_outline(f)), "holes": []}
            t = foot_top(f)
            out.append(_el(f, lid, W.solid(piece, t - float(f["d"]), t)))
        strips = [e for e in els if e["type"] == "footing"
                  and e.get("kind") == "strip"]
        splans = W.plan([as_wall(e, shrink=0.0) for e in strips])
        for f in strips:
            if skip(f):
                continue
            # 1 mm under the pads' top: where a strip runs into a pad the
            # two tops would share one plane (and flicker)
            t = foot_top(f)
            out.append(_el(f, lid, [pc_f for pc in splans.get(f["id"], ())
                                    for pc_f in W.solid(
                                        pc, t - float(f["d"]),
                                        t - SHRINK)]))
        # roofs: on the top of the level's walls
        wall_t = max((float(w["t"]) for w in mine), default=0.20)
        topped = [w for w in mine if W.top_of(w) is not None
                  or shape_now(w) is not None]
        for r in (e for e in els if e["type"] == "roof" and not skip(e)):
            rm = LV.mark(doc, "roof", r)
            if r.get("gtr") or r.get("dpa"):
                # (its downpipes go down to the ground, or a roof below —
                # R6: the build knows them, the roof alone does not)
                from . import roofdrain as RD
                if RD.active(r):
                    rm = dict(rm, _foot=RD.foot_fn(doc, elevations,
                                                   r["id"]))
            if r.get("kind") == "canopy" and r.get("cwall"):
                # (a canopy's braces / rods off its wall's doors and
                # windows — R4: the build knows them, the canopy alone not)
                from . import canopy as CN
                rm = dict(rm, _gaps=CN.gaps(r, doc),
                          _wtop=CN.wall_top(r, doc, li))
            if r.get("chim"):
                # (its chimneys stand on the level's floor — R5 lot 2)
                rm = dict(rm, _z0=li["z0"])
            if r.get("sol"):
                # (a flat roof's solar rows look to the project's North or
                # South — R7 lot 2: the build knows it, the roof alone not)
                from . import roofsolar as SO
                rm = dict(rm, _north=SO.north_of(doc))
            rf = roof_faces(rm, roof_base(r, li), wall_t)
            if topped and r.get("kind") not in ("flat", "hidden",
                                                 "canopy"):
                rf = _off_own_tops(rf, topped)
            out.append(_el(r, lid, rf))
        # ramps: from this level (or the ground) to another (ramps.py)
        rmps = [e for e in els if e["type"] == "ramp" and not skip(e)]
        if rmps:
            from . import ramps as R
            for r in rmps:
                out.append(_el(r, lid, R.faces(r, doc, elevations)))
        # stairs: the same, with steps (stairs.py)
        sts = [e for e in els if e["type"] == "stair" and not skip(e)]
        if sts:
            from . import stairs as ST
            for r in sts:
                out.append(_el(r, lid, ST.faces(r, doc, elevations)))
        # low walls & guards (guards.py, Pro): on the level's floor, an open
        # end stopping at the face of the wall it runs into
        gds = [e for e in els if e["type"] == "guard" and not skip(e)]
        try:
            from . import guards as GD     # (the Lite has no guards.py)
        except ImportError:
            gds = []
        if gds:
            union = None
            try:
                from shapely.geometry import Polygon
                from shapely.ops import unary_union
                union = unary_union([Polygon(pc["outer"],
                                             pc.get("holes") or []).buffer(0)
                                     for pcs in plans.values() for pc in pcs])
            except Exception:  # noqa: BLE001 — no trimming
                union = None
            follow = [r for r in gds if GD.opt(r, "on") in ("ground", "auto")]
            ground = GD.ground_fn(doc) if follow else None
            slabs = GD.slabs_of(doc, lid, z0) if any(
                GD.opt(r, "on") == "auto" for r in gds) else []
            on_roof = any(GD.opt(r, "on") == "roof" for r in gds)
            roofs = GD.roofs_of(doc, lid, under, z0) if on_roof else []
            # (a PITCHED roof under one: its foot follows the slope — R5,
            # onroof.py, 07/12/2026)
            regs = roof_regions(doc, lid, z0, under, mine) if on_roof else []
            for r in gds:
                out.append(_el(r, lid, GD.faces(r, z0, union, ground, slabs,
                                                roofs, under,
                                                GD.raised(doc, lid), regs)))
        # glass grids (glazing.py, Pro): free, or filling a wall's Opening
        gzs = [e for e in els if e["type"] == "glazing" and not skip(e)]
        try:
            from . import glazing as GZ    # (the Lite has no glazing.py)
        except ImportError:
            gzs = []
        for r in gzs:
            out.append(_el(r, lid, GZ.faces(
                r, doc, lambda l_: info[l_]["z0"] if l_ in info else z0)))
        # curtains and blinds (interior.py): on their openings
        for r in (e for e in els if e["type"] == "drapery" and not skip(e)):
            from . import interior as IN
            out.append(_el(r, lid, IN.faces(r, doc, info)))
        # feature ceilings (ceilings.py): in their rooms, found again from
        # the walls — they follow them
        for r in (e for e in els if e["type"] == "fceiling" and not skip(e)):
            from . import ceilings as CE
            out.append(_el(r, lid, CE.element_faces(r, doc, info)))
        # streets (streets.py, Pro): ALL the level's together — where two
        # meet, the corner is turned round; each keeps its part
        sts_ = [e for e in els if e["type"] == "street"]
        if sts_ and not all(skip(e) for e in sts_):
            try:
                from . import streets as SR    # (the Lite has none)
                got = SR.level_faces(sts_, doc.get("plot"), z0)
            except ImportError:
                got = {}
            for r in sts_:
                if not skip(r) and got.get(r["id"]):
                    out.append(_el(r, lid, got[r["id"]]))
        # profiles along a path (along.py, Pro): round a room's walls — found
        # again from them, so they follow — or along a line drawn
        pfs = [e for e in els if e["type"] == "profile" and not skip(e)]
        try:
            from . import along as AL      # (the Lite has none)
        except ImportError:
            pfs = []
        if pfs:                            # YOUR profiles: the project's
            from . import profiles as PF
            PF.add(doc.get("profile_types"))
        for r in pfs:
            out.append(_el(r, lid, AL.faces(r, doc, z0, under)))
        # copies along a path (copies.py, Pro): one group, every copy
        cps = [e for e in els if e["type"] == "copy" and not skip(e)]
        try:
            from . import copies as CP     # (the Lite has none)
        except ImportError:
            cps = []
        for r in cps:
            out.append(_el(r, lid, CP.faces(r, doc, z0, under)))
        # pieces adopted as they are (shaped.py — F3c): frozen, each face
        # its own look; its category goes in its tag (IFC, «Show»)
        from . import shaped as SP
        for r in (e for e in els if e["type"] == "shaped" and not skip(e)):
            out.append(dict(_el(r, lid, SP.faces(r, z0)),
                            cat=r.get("cat", "other")))
        # «Pattern panels» (patternface.py — P3 D6): a face made a panel; a
        # LINKED one (D6b) lies on its element's top, made again here — it
        # follows the element (gone, or its top no longer flat: none)
        from . import patternface as PF
        for r in (e for e in els if e["type"] == "panel" and not skip(e)):
            rings = None
            if r.get("on"):
                rings = panel_on(r, struct, mine, plans, z0, under)
                if not rings:
                    continue
            out.append(_el(r, lid, PF.faces(r, z0, rings)))
    if only is None:
        # every level built: FOUNDED is this document's — the faces asking
        # next (the joints, the looks) need not read it all again (62 ms
        # on his corporate building)
        try:
            _FD_SEEN[0], _FD_PARTS[0] = _fd_key(src), _fd_parts(src)
        except Exception:  # noqa: BLE001 — read again then, as before
            _FD_SEEN[0] = _FD_PARTS[0] = None
    return [e for e in out if e["faces"]]


def beam_magnets(cols: list[dict], tol: float = 0.02) -> list:
    """Where a beam is pulled to, over these columns: each one's centre —
    but where the AXES of two rows of columns (3 or more on one line)
    cross inside a column (a corner), that crossing instead of its centre:
    a ring of beams drawn corner to corner then runs on the side columns'
    axis, whatever the corner column's turn."""
    pts = [tuple(column_centre(c)) for c in cols]

    def axes(i):
        vals = sorted(p[i] for p in pts)
        out, run = [], []
        for v in vals:
            if run and v - run[-1] > tol:
                if len(run) >= 3:
                    out.append(sum(run) / len(run))
                run = []
            run.append(v)
        if len(run) >= 3:
            out.append(sum(run) / len(run))
        return out
    xs, ys = axes(0), axes(1)
    from shapely.geometry import Point, Polygon
    shapes = [Polygon(column_outline(c, 0.0)) for c in cols]
    taken, extra = set(), []
    for x in xs:
        for y in ys:
            q = Point(x, y)
            for k, sh in enumerate(shapes):
                if sh.buffer(1e-4).contains(q):
                    if math.dist(pts[k], (x, y)) > tol:
                        taken.add(k)
                        extra.append((round(x, 4), round(y, 4)))
                    break
    return [p for k, p in enumerate(pts) if k not in taken] + extra


#: the most a ramp's / stair's opening may be widened all round (m)
CLEAR_MAX = 1.0


def flight_cuts(doc: dict, elevations) -> dict:
    """{level id: [plan outlines]} — the ways the ramps and stairs open
    through the slabs they cross. Not stored: the hole follows the flight,
    and goes with it (ramps.py). «Opening in the slab: None» (``cut``
    False — a customer's ask, 2026-10-13): the slab stays whole, a hole is
    drawn by hand. «Clearance» (``clear``, m — his ask, 2026-10-15: room
    for the walls round a stair) widens the opening all round, square
    corners."""
    out: dict = {}
    for r in doc.get("structure") or []:
        if r.get("type") not in ("ramp", "stair") or why_not(r) is not None \
                or not r.get("cut", True):
            continue
        from . import ramps as R
        zs, ze = R.heights(r, doc, elevations)
        if r["type"] == "ramp":
            ps = R.pieces(r, zs, ze, R.length_of(r, zs, ze))
            polys = [R.piece_corners(p) for p in ps]
        else:
            from . import stairs as ST
            ps = ST.layout(r, zs, ze)
            polys = ST.well_of(r, ps, ze > zs)
        polys = cleared(r, polys, ps, ze > zs)
        for lid in R.through_levels(r, doc, elevations):
            out.setdefault(lid, []).extend(polys)
    return out


def cleared(r: dict, polys: list, ps: list, up: bool) -> list:
    """A flight's opening widened by its «Clearance» (``clear``) — never
    past the edge where it reaches the floor (a gap there between the last
    step and the slab: one would fall in)."""
    d = float(r.get("clear", 0.0) or 0.0)
    runs = [p for p in ps if p.get("run", True)]
    if d <= 1e-6 or not runs:
        return polys
    top = runs[-1] if up else runs[0]
    (cx, cy), (dx, dy) = top["c"], top["d"]
    if up:                      # it reaches the floor at its run's END
        cx, cy = cx + dx * top["l"], cy + dy * top["l"]
    else:                       # going down: at its first run's START
        dx, dy = -dx, -dy
    return widened(polys, d, ((cx, cy), (dx, dy)))


def widened(polys: list, d: float, edge=None) -> list:
    """The outlines grown ``d`` all round (mitred: square corners stay
    square), one outline where they meet; as they are when d ≤ 0.
    ``edge`` ((x, y), (dx, dy)): nothing grows past that line, the way
    (dx, dy) points."""
    d = min(max(d, 0.0), CLEAR_MAX)
    if d <= 1e-6 or not polys:
        return polys
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        base = unary_union([Polygon(p).buffer(0) for p in polys])
        g = base.buffer(d, join_style=2)
        if edge is not None:
            (px, py), (ux, uy) = edge
            vx, vy = -uy, ux
            big = 1000.0
            past = Polygon([(px + vx * big, py + vy * big),
                            (px + vx * big + ux * big, py + vy * big + uy * big),
                            (px - vx * big + ux * big, py - vy * big + uy * big),
                            (px - vx * big, py - vy * big)])
            # what lay past it from the start stays (it is the flight's own)
            g = g.difference(past).union(base)
    except Exception:  # noqa: BLE001 — no shapely: as it is
        return polys
    return [list(x.exterior.coords)[:-1]
            for x in getattr(g, "geoms", [g]) if not x.is_empty
            and x.geom_type == "Polygon"]


def _hole_issues(s: dict) -> dict:
    """{(what, i[, j]): why} — what is wrong with a slab's openings."""
    out: dict = {}
    holes = [h for h in s.get("holes") or [] if len(h) >= 3]
    if not holes:
        return out
    try:
        from shapely.geometry import Polygon
    except Exception:  # noqa: BLE001
        return out
    outer = Polygon(s["corners"])
    if not outer.is_valid:
        outer = outer.buffer(0)
    polys = []
    for i, h in enumerate(holes):
        p = Polygon(h)
        if not p.is_valid:
            out[("cross", i)] = "The opening's sides would cross"
            p = p.buffer(0)
        elif p.area < 0.01:
            out[("small", i)] = "Too small for an opening"
        if not outer.buffer(1e-6).contains(p):
            out[("edge", i)] = "The opening would go past the slab's edge"
        polys.append(p)
    for i, p in enumerate(polys):
        for j in range(i + 1, len(polys)):
            if p.intersects(polys[j]):
                out[("meet", i, j)] = "It runs into another opening of " \
                                      "that slab"
    return out


def holes_fit(s: dict, before: dict | None = None) -> str | None:
    """Why a slab's openings can't stand as they are (None = they can):
    each a plain outline, not too small, inside the slab, clear of the
    others (an opening edited by its grips — his ask, 2026-10-15).
    ``before``: the slab as it was — what was already wrong there is let
    be (an old file's opening left outside its slab, found in his test
    file: it must not lock the slab's other edits)."""
    old = _hole_issues(before) if before else {}
    for k, why in _hole_issues(s).items():
        if k not in old:
            return why
    return None


def slab_openings(struct: list[dict], lid, ramp_cuts: dict) -> list:
    """The plan outlines where level ``lid``'s slab is OPEN: the openings
    drawn in its slabs, and the ways ramps / stairs take through it."""
    if lid is None:
        return []
    out = [list(h) for s in struct if s.get("type") == "slab"
           and s.get("level") == lid for h in s.get("holes") or []
           if len(h) >= 3]
    out += [list(p) for p in ramp_cuts.get(lid, ()) if len(p) >= 3]
    return out


def cut_pieces(pieces, cuts) -> list:
    """Plan pieces ({outer, holes}) with the ``cuts`` outlines taken out —
    each piece left a piece of its own (a beam cut in two by an opening)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    try:
        hole = unary_union([Polygon(c).buffer(0) for c in cuts])
    except Exception:  # noqa: BLE001 — a bad outline cuts nothing
        return list(pieces)
    out = []
    for pc in pieces:
        try:
            poly = Polygon(pc["outer"], pc.get("holes") or []).buffer(0)
            if not poly.intersects(hole):
                out.append(pc)
                continue
            rest = poly.difference(hole)
        except Exception:  # noqa: BLE001
            out.append(pc)
            continue
        for g in getattr(rest, "geoms", [rest]):
            if g.is_empty or g.area < 1e-6:
                continue
            out.append({"outer": _ccw(list(g.exterior.coords)[:-1]),
                        "holes": [list(reversed(_ccw(list(r.coords)[:-1])))
                                  for r in g.interiors]})
    return out


def hole_place(slabs: list[dict], hole) -> tuple:
    """(slab, reason): the slab an opening drawn at ``hole`` goes
    through — the one that holds it all, clear of its other openings."""
    from shapely.geometry import Polygon
    h = Polygon(hole)
    if not h.is_valid or h.area < 0.01:
        return None, "Too small for an opening"
    why = "Draw the opening inside a slab of this level"
    for s in slabs:
        outer = Polygon(s["corners"])
        if not outer.is_valid:
            outer = outer.buffer(0)
        if not outer.buffer(1e-6).contains(h):
            continue
        if any(Polygon(o).intersects(h) for o in s.get("holes") or []):
            # (the next slab may take it: a slab of his own over the
            # floor's, the stair's well already open in the floor — his
            # screen, 2026-10-26: «simplesmente não corta»)
            why = "It runs into another opening of that slab"
            continue
        return s, None
    return None, why


def cut_opening(slabs: list[dict], hole, prefer=()) -> tuple:
    """(slab, its new corners, its new holes, reason) — an opening drawn
    at ``hole`` cut FREELY out of a slab of this level (his ask,
    2026-11-11: «a gente quer liberdade de corte»):

    * touching or overlapping an opening already there, the two become
      ONE (a second cut beside the first was refused: shapely's
      ``intersects`` counts a shared side);
    * running over the slab's edge, it notches the outline;
    * the slab picked: a selected one (``prefer``: ids) first, then the
      one the cut takes most of.

    Refused (slab None, with the reason): too small, on no slab, or a cut
    that would split the slab in two."""
    from shapely.geometry import Polygon
    from shapely.ops import snap
    h = Polygon(hole)
    if not h.is_valid:
        h = h.buffer(0)
    if h.is_empty or h.area < 0.01:
        return None, None, None, "Too small for an opening"
    best = []
    for s in slabs:
        try:
            solid = Polygon(s["corners"],
                            [list(o) for o in s.get("holes") or []])
            if not solid.is_valid:
                solid = solid.buffer(0)
            took = solid.intersection(h).area
        except Exception:  # noqa: BLE001 — a broken outline: not this one
            continue
        if took > 1e-6:
            best.append((s["id"] not in prefer, -took, s, solid))
    if not best:
        return None, None, None, "Draw the opening on a slab of this level"
    best.sort(key=lambda t: t[:2])
    why = None
    for _p, _t, s, solid in best:
        hs = snap(h, solid, 0.005)       # a corner 2 mm off a side: on it
        rest = solid.difference(hs)
        if rest.geom_type == "MultiPolygon":
            rest = [p for p in rest.geoms if p.area > 1e-4]
            if len(rest) != 1:
                why = "That cut would split the slab in two"
                continue
            rest = rest[0]
        if rest.is_empty or rest.area < 0.01:
            why = "That cut would take the whole slab"
            continue
        rest = rest.simplify(1e-4, preserve_topology=True)
        outer = [[round(x, 4), round(y, 4)]
                 for x, y in list(rest.exterior.coords)[:-1]]
        if (_area(outer) > 0) != (_area(s["corners"]) > 0):
            outer.reverse()                  # its corners turn as before
        holes = [[[round(x, 4), round(y, 4)]
                  for x, y in list(r.coords)[:-1]] for r in rest.interiors]
        return s, outer, holes, None
    return None, None, None, why


def same_place(a: dict, b: dict) -> bool:
    """Two slabs of a level at the same height (one within the other's
    thickness) — side by side or over each other."""
    if a.get("level") != b.get("level"):
        return False
    ta, tb = float(a.get("offset", 0.0)), float(b.get("offset", 0.0))
    lo = max(ta - float(a.get("t", 0.2)), tb - float(b.get("t", 0.2)))
    return min(ta, tb) - lo > 0.01


def slab_twins(slabs: list[dict], slab: dict, hole, picked: bool) -> list:
    """The OTHER slabs standing in the same place as ``slab`` where an
    opening is cut (``hole``): two slabs over each other, one shows as
    one — the opening cut in one of them left its lines on the other, no
    opening (his house, 24/11/2026). One wholly inside the opening stays
    (a plate set in it). ``picked``: a slab chosen by hand — only those
    that cover most of it."""
    from shapely.geometry import Polygon

    def solid(s):
        p = Polygon(s["corners"], [list(o) for o in s.get("holes") or []])
        return p if p.is_valid else p.buffer(0)
    h = Polygon(hole)
    if not h.is_valid:
        h = h.buffer(0)
    out = []
    try:
        mine = solid(slab)
    except Exception:  # noqa: BLE001
        return out
    for s in slabs:
        if s.get("id") == slab.get("id") or not same_place(s, slab):
            continue
        try:
            p = solid(s)
            if p.intersection(mine).intersection(h).area < 0.01 \
                    or p.difference(h).area < 0.01:
                continue
            if picked and p.intersection(mine).area < 0.5 * mine.area:
                continue
        except Exception:  # noqa: BLE001 — a broken outline: not this one
            continue
        out.append(s)
    return out


#: m — two slabs this near in height (their tops) are one over the other
DOUBLE_Z = 0.02
#: m — half the strip two slabs side by side may share (a wall's thickness)
DOUBLE_EDGE = 0.20


def slab_doubled(a: dict, b: dict) -> bool:
    """Slab ``a`` lies over slab ``b``: the same level and height, sharing
    more than the strip under a wall (or half of the smaller one). Its
    openings are not it — a plate set in one is no double. A block is none
    (a solid, put anywhere)."""
    if a.get("level") != b.get("level") or a.get("block") or b.get("block") \
            or bool(a.get("ceiling")) != bool(b.get("ceiling")) \
            or abs(slab_top(a) - slab_top(b)) > DOUBLE_Z:
        return False
    from shapely.geometry import Polygon
    try:
        pa, pb = (Polygon(s["corners"], [list(h) for h in
                                         s.get("holes") or []]).buffer(0)
                  for s in (a, b))
        both = pa.intersection(pb)
        least = min(pa.area, pb.area)
        return both.area > 0.01 and (
            both.area >= 0.5 * least
            or not both.buffer(-DOUBLE_EDGE, join_style=2).is_empty)
    except Exception:  # noqa: BLE001 — a broken outline: not judged
        return False


def doubles_of(slab: dict, slabs: list) -> list:
    """The slabs there (``slabs``) the new ``slab`` would lie over — an
    excavation's automatic one gives way to one drawn over it (autoslabs)."""
    from . import autoslabs
    return [s for s in slabs if s.get("type") == "slab"
            and s.get("id") != slab.get("id", "") and slab_doubled(slab, s)
            and not (autoslabs.key_of(s)
                     and autoslabs._covered(s["corners"], [slab]))]


#: what moves a slab: its opening closed, its name, its look are not it
SLAB_PLACE = ("corners", "offset", "ch", "t", "base", "level")


def no_doubles(before: dict, doc: dict) -> tuple:
    """(``doc`` without the slabs put over another one, [(its name, the
    other's name, whether it went back)]) — his rule, 24/11/2026: «there is a slab already, I made
    another: it has to block and warn». One made (drawn, copied in the host)
    is left out; one moved / dragged there goes back. Doubles that were
    there stay; levels / walls that change (a level repeated): not judged."""
    if before.get("levels") != doc.get("levels") \
            or before.get("walls") != doc.get("walls"):
        return doc, []
    was = {s["id"]: s for s in before.get("structure") or ()
           if s.get("type") == "slab" and s.get("id")}
    slabs = [s for s in doc.get("structure") or ()
             if s.get("type") == "slab"]
    moved = [s for s in slabs if s.get("id") not in was
             or any(s.get(k) != was[s["id"]].get(k) for k in SLAB_PLACE)]
    if not moved:
        return doc, []
    out, gone, back = [], set(), {}
    for s in reversed(moved):                # (two at once: the first stays)
        old = was.get(s.get("id"))
        rest = [x for x in slabs if x is not s and id(x) not in gone]
        hit = next((x for x in doubles_of(s, rest)
                    if old is None or was.get(x.get("id")) is None
                    or not slab_doubled(old, was[x["id"]])), None)
        if hit is None:
            continue
        out.append((s.get("name") or "", hit.get("name") or "",
                    old is not None))
        gone.add(id(s))
        if old is not None:
            back[id(s)] = old
    if not gone:
        return doc, []
    return dict(doc, structure=[
        back.get(id(s), s) for s in doc["structure"]
        if id(s) not in gone or id(s) in back]), out[::-1]


def twin_openings(before: dict, doc: dict) -> dict:
    """An opening CLOSED or MOVED in a slab, closed / moved in the slabs
    in the same place that had the very same one (``slab_twins``)."""
    from . import curved as CV
    old = {s.get("id"): s for s in before.get("structure") or ()
           if s.get("type") == "slab" and s.get("holes")}
    if not old:
        return doc
    new = {s.get("id"): s for s in doc.get("structure") or ()
           if s.get("type") == "slab"}
    todo: dict = {}
    for sid, o in old.items():
        n = new.get(sid)
        if n is None or n.get("holes") == o["holes"]:
            continue
        now = n.get("holes") or []
        gone = [h for h in o["holes"]
                if not any(CV.same_loop(h, k) for k in now)]
        came = [j for j, k in enumerate(now)
                if not any(CV.same_loop(h, k) for h in o["holes"])]
        if len(gone) != 1 or len(came) > 1 \
                or (len(came) == 1) != (len(now) == len(o["holes"])):
            continue
        for tid, t in new.items():
            if tid == sid or tid not in old or tid in todo \
                    or t.get("holes") != old[tid]["holes"] \
                    or not same_place(t, n):
                continue
            hit = [j for j, h in enumerate(t["holes"])
                   if CV.same_loop(h, gone[0], 2e-3)]
            if len(hit) != 1:
                continue
            j = hit[0]
            hc = list(t.get("hole_curves") or [])
            hc += [None] * (len(t["holes"]) - len(hc))
            hs = [list(h) for h in t["holes"]]
            if came:
                hs[j] = [list(p) for p in now[came[0]]]
                ncv = n.get("hole_curves") or []
                hc[j] = ncv[came[0]] if came[0] < len(ncv) else None
            else:
                del hs[j], hc[j]
            todo[tid] = CV._tidy_holes(dict(t, holes=hs), hc)
    if not todo:
        return doc
    return dict(doc, structure=[todo.get(s.get("id"), s)
                                for s in doc["structure"]])


def beam_own(e: dict) -> bool:
    """A beam at a height of its own (not under the slab above)."""
    return e.get("zmode") == "own"


def beam_top(e: dict, z0: float, li: dict) -> float:
    """A beam's top (nominal): the top of its level — under the floor
    above — or, at its own height, its floor + «zt» (Badis, 2026-10-18)."""
    if beam_own(e):
        return z0 + float(e.get("zt", 2.5))
    return z0 + li["height"]


def in_one_wall(e: dict, walls: list[dict]) -> bool:
    """A fitted column, or a beam lying wholly within one wall: it is
    INSIDE the wall — hidden while the walls are shown (its lines showed
    through them in a raking view; nothing of it is to be seen anyway)."""
    if not e.get("fit"):
        return False
    if e["type"] == "column":
        # fitted once, but still standing in a wall NOW? A fitted column
        # moved / copied off it (or its wall moved, deleted) kept «fit» and
        # vanished with the walls on (Stephan's support, 2026-10-18)
        return bool(_walls_at(column_centre(e), walls))
    for w in walls:
        if W.why_not(w) is not None or w.get("kind", "line") != "line":
            continue
        if _gridded(w):
            continue                   # (under a grid wall: seen)
        s = W.centre(w)
        if all((-1e-6 <= f <= 1 + 1e-6) and
               abs(off) <= float(w["t"]) / 2 + FIT_TOL
               for f, off in (s.project(e["a"]), s.project(e["b"]))):
            return True
    return False


def roof_regions(doc: dict, lid: str, z0: float, under: float,
                 walls=None) -> list:
    """The tops of level ``lid``'s roofs, slope by slope (onroof.py — R5,
    07/12/2026): what a thing «standing on the roof» stands on."""
    try:
        from . import onroof as OR
        return OR.level_regions(doc, lid, z0, under, walls)
    except Exception:  # noqa: BLE001 — none: it stands as ever
        return []


def column_on_roof(doc: dict, info: dict, lid: str, c: dict,
                   regs=None):
    """A column «Stands on: The roof» (R5, 07/12/2026) over one of its
    level's roofs: (the roof's top at its centre, the lowest roof top
    under it, the regions) — its base and height are measured from that
    centre point; None: on its floor, as ever (no key, or no roof under
    its centre)."""
    if c.get("on") != "roof" or lid not in info:
        return None
    li = info[lid]
    if regs is None:
        regs = roof_regions(doc, lid, li["z0"], li["under"])
    if not regs:
        return None
    from . import onroof as OR
    cx, cy = column_centre(c)
    ref = OR.z_at(regs, cx, cy)
    if ref is None:
        return None
    try:
        from shapely.geometry import Polygon
        got = OR.span(regs, Polygon(column_outline(c, 0.0)).buffer(0))
    except Exception:  # noqa: BLE001
        got = None
    lo = ref if got is None else min(got[0], ref)
    return ref, lo, regs


def column_span(doc: dict, info: dict, lid: str, c: dict,
                floors=None, regs=None) -> tuple[float, float]:
    """(foot, top) a column of level ``lid`` is built between — ``build``'s
    and a grid wall's (its base and capital notch the grid: gridwall.py).
    On the ROOF (``column_on_roof``): from the roof's top at its centre."""
    li = info[lid]
    z0, under = li["z0"], li["under"]
    rf = column_on_roof(doc, info, lid, c, regs)
    if rf is not None:
        ref = rf[0]
        h = (under - z0) if c.get("height", "level") == "level" \
            else float(c["height"])
        return ref + float(c.get("base", 0.0)) + SHRINK, ref + h - SHRINK
    if floors is None:
        floors = [v["z0"] for v in info.values()]
    top = (under if c.get("height", "level") == "level"
           else z0 + float(c["height"])) - SHRINK
    # a tall column reaching a floor (its top in that slab's top
    # face): 1 cm under it, as a beam — its edges showed through
    for f in floors:
        if f - TOP_GAP < top <= f + 0.002:
            top = f - TOP_GAP
    bot = z0 + float(c.get("base", 0.0)) + SHRINK   # its base
    if float(c.get("base", 0.0)) <= 0:    # (a raised base: his)
        g = ground_below(doc, info, lid, column_centre(c))
        if g is not None:
            bot = min(bot, g + SHRINK)  # down to the pit's floor
    return bot, top


def _column_faces(c: dict, piece: dict, bot: float, top: float) -> list:
    """A column's faces: its shaft, with its base and capital (Pro). A
    shaft that NARROWS (its form, sectionlib.py — phase 4): its section
    scaled up it round its centre."""
    from . import sectionlib as SL
    sc = SL.scales(c)

    def shaft(z0, z1):
        if len(sc) == 2 and abs(sc[1][1] - 1.0) < 1e-12:
            return W.solid(piece, z0, z1)
        return SL.faces(piece, z0, z1, sc, column_centre(c))
    if c.get("cbase", "none") == "none" and c.get("ccap", "none") == "none":
        return shaft(bot, top)
    if is_poly(c):          # (a base / capital exists only for the rectangle
        return shaft(bot, top)   # and the round one: its window says so)
    try:
        from . import column_orders as CO    # (the Lite has none)
    except ImportError:
        return shaft(bot, top)
    return CO.faces(c, shaft, bot, top)


def panel_on(r: dict, struct: list, walls: list, plans: dict, z0: float,
             under: float) -> list | None:
    """The rings (in the model) of the TOP a linked «Pattern panel» lies on
    (P3 D6b): a slab's / a ceiling's / a block's top, a wall's with a level
    top (its plan as built, joined) — None: its element gone, or its top
    not flat (a sloped block, a gable, a wall with a shape)."""
    eid = (r.get("on") or {}).get("el")
    s = next((e for e in struct if e.get("id") == eid), None)
    if s is not None:
        if s.get("type") != "slab" or s.get("level") != r.get("level"):
            return None
        if any(abs(float(v)) > 1e-6 for v in s.get("zc") or ()):
            return None
        top = z0 + slab_top(s)
        outer = [(float(p[0]), float(p[1])) for p in s.get("corners") or ()]
        if len(outer) < 3:
            return None
        if _area(outer) < 0:                  # (its top faces up)
            outer.reverse()
        return [[(x, y, top) for x, y in outer]] + [
            [(float(p[0]), float(p[1]), top) for p in h]
            for h in s.get("holes") or () if len(h) >= 3]
    w = next((x for x in walls if x.get("id") == eid), None)
    if w is None or w.get("profile") or W.top_of(w) is not None \
            or w.get("gw") or w.get("cw") or w.get("grid"):
        return None
    top = under if w.get("height", "level") == "level" \
        else z0 + float(w["height"])
    pcs = [pc for pc in plans.get(eid) or () if len(pc["outer"]) >= 3]
    if not pcs:
        return None
    pc = max(pcs, key=lambda q: abs(_area(q["outer"])))
    outer = [(float(x), float(y)) for x, y in pc["outer"]]
    if _area(outer) < 0:
        outer.reverse()
    return [[(x, y, top) for x, y in outer]] + [
        [(float(x), float(y), top) for x, y in h]
        for h in pc.get("holes") or () if len(h) >= 3]


def panel_on_why(e: dict, wall: bool = False) -> str | None:
    """None: a linked «Pattern panel» lies on this element's top (P3 D6b)
    — else why not (its top not level)."""
    from . import patternface as PF
    if wall:
        if e.get("profile") or W.top_of(e) is not None or e.get("gw") \
                or e.get("cw") or e.get("grid"):
            return PF.WHY_ON_WALL
        return None
    if e.get("type") != "slab" or any(abs(float(v)) > 1e-6
                                      for v in e.get("zc") or ()):
        return PF.WHY_ON_SLAB
    return None


def _el(e: dict, lid: str, faces) -> dict:
    return {"kind": e["type"], "id": e["id"], "name": e["name"],
            "level": lid, "faces": faces}
