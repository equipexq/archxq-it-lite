# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""INTERIOR ▸ CURTAINS & BLINDS (PLANO_INTERIORES.md, C1–C4, 16/12/2026 — Pro).

A curtain belongs to its OPENING (a window, a door, an empty one): the
record keeps the opening's id and what was chosen, never a place — it is
read again at every rebuild, so it follows the window moved, resized or
gone, the ceiling and the walls beside it.

    {"type": "drapery", "op", "room": "in" | "out", "kind": "wave"…}

By itself (his rule, «the best by default»): the room's side, the opening
+ 20 cm each side — stopped by the next wall, a column, half way to the
next window —, from the ceiling to 1 cm over the floor, two leaves over
1.20 m, 30 % open. A blind: inside the reveal when it fits, else on the
wall. The shapes are ``drapery``'s; this module puts them in their place.

C4: ``span`` — "window" (above); "wall": a curtain along a whole wall, from
the wall beside to the next (``wall`` its id, ``pos`` the place clicked
along its centre line; ``endr`` / ``endl`` what is left free at its two
ends); "corner": the same, going on round the corner nearer to ``pos``.
A curved wall: along its curve. A window that turns a corner: round it.
"""
from __future__ import annotations

import math

from . import blinds as B
from . import drapepath as DP
from . import draperods as H
from . import drapery as D

#: the fabrics' colours (model keeps the keys, library shows the names)
COLORS = {"white": (0.93, 0.93, 0.92), "linen": (0.80, 0.74, 0.65),
          "sand": (0.72, 0.62, 0.47), "grey": (0.62, 0.63, 0.65),
          "charcoal": (0.22, 0.23, 0.25), "blue": (0.31, 0.40, 0.50),
          "teal": (0.12, 0.42, 0.42), "green": (0.40, 0.48, 0.36),
          "mustard": (0.80, 0.58, 0.18), "terracotta": (0.72, 0.36, 0.24),
          "rose": (0.80, 0.56, 0.56), "wine": (0.40, 0.12, 0.17)}
#: the track's / the blind's metal
TRACKS = {"white": (0.93, 0.93, 0.92), "black": (0.07, 0.07, 0.08),
          "silver": (0.62, 0.63, 0.65), "brass": (0.72, 0.56, 0.28),
          "bronze": (0.27, 0.20, 0.14), "wood": (0.42, 0.27, 0.16)}
#: a pelmet box's colours («fabric»: the curtain's own)
BOXES = {"white": (0.93, 0.93, 0.92), "wood": (0.50, 0.34, 0.21),
         "black": (0.10, 0.10, 0.11)}
#: the slats' and the shutters' colours
SLATS = {"white": (0.93, 0.93, 0.92), "ivory": (0.90, 0.86, 0.76),
         "silver": (0.70, 0.71, 0.73), "grey": (0.62, 0.63, 0.65),
         "charcoal": (0.22, 0.23, 0.25), "black": (0.09, 0.09, 0.10),
         "birch": (0.84, 0.72, 0.54), "oak": (0.72, 0.54, 0.34),
         "honey": (0.66, 0.41, 0.20), "cherry": (0.50, 0.24, 0.14),
         "walnut": (0.37, 0.23, 0.14), "wenge": (0.18, 0.12, 0.09)}
#: a set's heading, by itself
SET_HEAD = {"boxed": "pencil", "tied": "pencil", "cafe": "tab"}
#: every choice's usual value (``model._DRAPE_*`` — one place)
BLINDS = ("roller", "dual", "roman", "venetian", "alu", "honeycomb",
          "shutters")      # they go up (or fold): the reveal's
DROPS = ("vertical", "panel")       # drawn aside: hung as the curtains
SLATTED = ("venetian", "alu", "shutters")     # in the slats' colours
SIDE_BY_SIDE = ("roller", "dual", "roman", "venetian", "alu", "honeycomb")
ONE_BLIND = 2.20           # m: a wider opening takes two, three…
BETWEEN = 0.010            # m: from one to the next
ONE_LEAF = 1.20            # m: an opening up to this takes one leaf
OFF_WALL = 0.10            # m: the cloth's middle off the wall's face
APART = 0.14               # m: two tracks' distance
DEEP = 0.07                # m: half a cloth's folds, and some air
DEEPER = {"eyelet": 0.09, "tab": 0.09, "inverted": 0.08}
CLEAR = 0.010              # m: before a moulding, a baseboard
SIDE_GAP = 0.01            # m: clear of the wall beside
TOP_GAP = 0.001            # m: under the ceiling (coplanar: 1 mm)
REVEAL = 0.062             # m: what a blind needs to hang in the reveal
FRAME_OFF = 0.037          # m: the window frame's inner face, off centre
BLIND_PAST = 0.05          # m: on the wall, past the opening


def is_blind(r: dict) -> bool:
    return r.get("kind") in BLINDS


def is_drop(r: dict) -> bool:
    return r.get("kind") in DROPS


def span_of(r: dict) -> str:
    """"window" / "wall" / "corner": a blind is always a window's."""
    if is_blind(r) or r.get("kind") == "cafe":
        return "window"
    k = opt(r, "span")
    return k if k in ("wall", "corner") else "window"


def units_of(r: dict, W: float) -> int:
    """How many blinds side by side."""
    if r.get("kind") not in SIDE_BY_SIDE:
        return 1
    k = opt(r, "units")
    return max(1, math.ceil(W / ONE_BLIND - 1e-6)) if k == "auto" else int(k)


def opens_of(r: dict, n: int) -> list:
    """How open each one is."""
    own = r.get("opens") or []
    return [float(own[i]) if i < len(own) else float(opt(r, "opened"))
            for i in range(n)]


def _body(r: dict) -> tuple:
    """(what it takes of a reveal, its middle behind the wall's face there,
    how far it reaches from its middle to the room) — m."""
    half = float(opt(r, "slat")) / 2
    return {"venetian": (2 * half + 0.012, -(half + 0.008), half + 0.010),
            "alu": (0.036, -0.022, max(half, 0.014) + 0.012),
            "roman": (0.036, -0.018, 0.045),
            "honeycomb": (0.038, -0.020, 0.018),
            "shutters": (0.062, -0.002, 0.0)}.get(
                r.get("kind"), (REVEAL, -0.033, 0.030))


#: m: a leaf folded out further than this is not walked round
OUT_MOST = 0.25


def _out(b: dict, o: dict, half: float, proud: float) -> float:
    """How far a blind stands out of the wall's face, on that opening."""
    need, axis, reach = _body(b)
    if b.get("kind") == "shutters":           # its leaves, half open
        W = float(o["w"])
        leaf = (W - 2 * B.FRAME) / max(B.leaves_for(W), 1)
        return min(leaf * math.sin(math.pi / 2 * min(max(float(
            opt(b, "opened")), 0.0), 1.0)) + 0.01, OUT_MOST)
    if in_reveal(b, {"half": half}):
        return axis + reach
    return proud + 0.005 + need


def followers(new: dict, ids) -> set:
    """The curtains to hang again when those elements changed: the ones
    before a blind (they stand clear of it)."""
    els = [e for e in new.get("structure") or []
           if e.get("type") == "drapery"]
    ops = {e.get("op") for e in els if e["id"] in ids and is_blind(e)}
    lids = {e.get("level") for e in els if e["id"] in ids and is_blind(e)}
    return {e["id"] for e in els if not is_blind(e) and (
        e.get("op") in ops or span_of(e) != "window"
        and e.get("level") in lids)}


def _deep(r: dict, at: dict) -> float:
    """What a curtain, a drop needs from its middle to the wall."""
    k = r.get("kind")
    if k == "vertical":
        return float(opt(r, "slat")) / 2 + 0.006
    if k == "panel":
        W = at["s1"] - at["s0"] + 2 * float(opt(r, "ext"))
        m = B.panels_of(W / leaves_of(r, at), float(opt(r, "wide")))[0]
        return m * B.P_STEP / 2 + 0.008
    return DEEPER.get(head_of(r), DEEP)


def opt(r: dict, key: str):
    v = r.get(key)
    if v is not None:
        return v
    from . import model as M
    if key in M._DRAPE_SIZES:
        return M._DRAPE_SIZES[key][2]
    return M._DRAPE_CHOICES[key][0]


def head_of(r: dict) -> str:
    """Its heading: its own kind, or the one chosen for a set."""
    from . import model as M
    k = r.get("kind")
    if k in M._DRAPE_HEADS:
        return k
    h = opt(r, "head")
    return SET_HEAD.get(k, "wave") if h == "auto" else h


def rail_of(r: dict) -> str:
    """"rod" / "track": the eyelets, the loops, the pocket need a rod, a
    wave its track; a café curtain is always on a rod."""
    h = head_of(r)
    if h in H.ON_ROD:
        return "rod"
    if h == "wave":
        return "track"
    return "rod" if r.get("kind") == "cafe" else opt(r, "rail")


def pelmet_of(r: dict) -> str:
    if is_blind(r):
        return "none" if r.get("kind") == "shutters" else opt(r, "cassette")
    p = opt(r, "pelmet")
    if r.get("kind") == "cafe":
        return "none"
    return "box" if r.get("kind") == "boxed" and p == "none" else p


def why_not(r: dict) -> str | None:
    if r.get("wall"):
        if span_of(r) != "window" or r.get("op"):
            return None
        return "A blind goes in a window — there is none behind it"
    return None if r.get("op") else "Its window is gone"


def host_of(r: dict, doc: dict) -> tuple:
    """(its opening, its wall) — (None, None) when gone."""
    o = next((x for x in doc.get("openings") or [] if x["id"] == r.get("op")),
             None)
    w = next((x for x in doc.get("walls") or []
              if o is not None and x["id"] == o["wall"]), None)
    if w is None or w.get("kind", "line") != "line":
        return None, None
    return o, w


def stands(r: dict, doc: dict) -> tuple:
    """(its opening — None: along a wall —, its wall, the place along the
    wall's centre line); (None, None, 0.0): gone."""
    if span_of(r) != "window":
        w = next((x for x in doc.get("walls") or []
                  if x["id"] == r.get("wall")), None)
        if w is not None:
            return None, w, float(r.get("pos") or 0.0)
        o, w = host_of(r, doc)         # (just asked of a window's)
        return None, w, float(o["pos"]) if o else 0.0
    o, w = host_of(r, doc)
    return o, w, float(o["pos"]) if o else 0.0


def to_floor(r: dict, doc: dict) -> bool:
    """Nothing to stop it «under the sill»: a door, a wall with no window
    or with a door."""
    o, w, _pos = stands(r, doc)
    if w is None:
        return False
    ops = [o] if o is not None else [
        x for x in doc.get("openings") or [] if x["wall"] == w["id"]]
    return not ops or any(float(x.get("sill", 0.0)) <= 0.30 for x in ops)


def _level_plan(doc: dict, lid: str) -> dict:
    """The level's walls in plan, joined — kept while they are the same
    (a house's curtains all ask)."""
    from . import walls as W
    mine = [w for w in doc.get("walls") or [] if w["level"] == lid]
    key = repr([(w["id"], w.get("a"), w.get("b"), w.get("m"), w.get("c"),
                 w.get("r"), w.get("t"), w.get("align"), w.get("side"),
                 w.get("kind")) for w in mine])
    got = _level_plan.kept
    if got is None or got[0] != key:
        from shapely.geometry import Polygon
        polys = {}
        for wid, pcs in W.plan(mine).items():
            ps = [Polygon(pc["outer"], pc.get("holes") or []).buffer(0)
                  for pc in pcs]
            polys[wid] = [p for p in ps if not p.is_empty]
        got = _level_plan.kept = (key, polys)
    return got[1]


_level_plan.kept = None


def _mouldings(doc: dict, lid: str, li: dict) -> list:
    """The level's profiles (a cornice, a baseboard, a rail along the
    walls) as built: [[loop, …]] — kept while nothing they read changes."""
    mine = [e for e in doc.get("structure") or []
            if e.get("type") == "profile" and e.get("level") == lid]
    if not mine:
        return []
    ws = [w for w in doc.get("walls") or [] if w["level"] == lid]
    ids = {w["id"] for w in ws}
    key = repr((mine, ws, [o for o in doc.get("openings") or []
                           if o.get("wall") in ids],
                doc.get("profile_types"), li["z0"], li["under"]))
    got = _mouldings.kept
    if got is None or got[0] != key:
        try:
            from . import along as AL
            from . import profiles as PF
            PF.add(doc.get("profile_types"))
        except ImportError:                 # (the Lite has none)
            return []
        out = []
        for e in mine:
            try:
                out.append([f["loop"] for f in AL.faces(
                    e, doc, li["z0"], li["under"])])
            except Exception:  # noqa: BLE001 — that one: not read
                continue
        got = _mouldings.kept = (key, out)
    return got[1]


_mouldings.kept = None


def _ledges(doc, lid, li, leg, a: float, b: float) -> tuple:
    """What stands out of the wall between ``a`` and ``b``: [(foot, top,
    how far)], one per moulding — and out of the walls beside: [(foot,
    top, s from, s to)]."""
    front, beside = [], []
    for loops in _mouldings(doc, lid, li):
        here = []
        for lp in loops:
            got = [leg.read(p) for p in lp]
            ss, ts = [q[0] for q in got], [q[1] for q in got]
            zs = [p[2] for p in lp]
            if max(ts) < 0.003 or min(ts) > 0.45:
                continue
            if max(ts) > 0.60:              # along a wall that comes in
                if max(ss) - min(ss) < 0.45:
                    beside.append((min(zs), max(zs), min(ss), max(ss)))
            elif max(ss) > a and min(ss) < b:
                here.append((min(zs), max(zs), max(ts)))
        if here:
            front.append((min(h[0] for h in here), max(h[1] for h in here),
                          max(h[2] for h in here)))
    return front, beside


def _runs(shape, at) -> list:
    """[(lo, hi)] of a shape along ``at`` (a function: point → s)."""
    out = []
    for g in getattr(shape, "geoms", [shape]):
        if g.is_empty or not hasattr(g, "exterior"):
            continue
        ss = [at(q) for q in g.exterior.coords]
        out.append((min(ss), max(ss)))
    return out


def _side_of(r: dict, w: dict) -> float:
    """+1: the room is on the left of the wall's centre line."""
    side = 1.0 if w.get("kind") == "circle" \
        or float(w.get("side", 1)) >= 0 else -1.0
    return -side if r.get("room") == "out" else side


def _run(doc: dict, w: dict, side: float, x: float) -> dict:
    """A wall's face at ``x``: {"w", "leg", "side", "lo", "hi"} — as far as
    there is wall behind it and nothing before it (a wall that comes in, a
    column) — and who stops it there ("lo_by", "hi_by": a wall's id)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    from . import structure as S
    from . import walls as W
    leg = DP.Leg(W.centre(w), float(w["t"]) / 2, side)
    out = {"w": w, "leg": leg, "side": side, "lo_by": None, "hi_by": None}
    round_ = w.get("kind") == "circle"
    if leg.kind == "line":
        a, b = x - 60.0, x + 60.0
    elif round_:
        a, b = x - leg.L / 2 + 0.02, x + leg.L / 2 - 0.02
    else:
        a, b = -0.6, leg.L + 0.6
    lo, hi = (a, b) if round_ else (-1e9, 1e9)

    def at(q):
        return leg.read(q, (a + b) / 2)[0]

    def strip(t0, t1):
        return Polygon(leg.band(a, b, t0, t1)).buffer(0)
    try:
        polys = _level_plan(doc, w["level"])
        if not round_:
            back = unary_union([p for ps in polys.values()
                                for p in ps]).intersection(
                                    strip(-0.05, -0.01))
            for p, q in _runs(back, at):
                if p <= x <= q:
                    lo, hi = p, q
        front = strip(0.02, OFF_WALL + DEEP)
        things = [(i, p) for i, ps in polys.items() if i != w["id"]
                  for p in ps]
        things += [(None, Polygon(S.column_outline(c, 0.0)))
                   for c in doc.get("structure") or []
                   if c.get("type") == "column" and c["level"] == w["level"]
                   and not c.get("fit")]
        for i, p in things:
            for c, d in _runs(p.intersection(front), at):
                if d <= x and d + SIDE_GAP > lo:
                    lo, out["lo_by"] = d + SIDE_GAP, i
                elif c >= x and c - SIDE_GAP < hi:
                    hi, out["hi_by"] = c - SIDE_GAP, i
    except Exception:  # noqa: BLE001 — its own wall, end to end
        lo, hi = max(lo, 0.0), min(hi, leg.L)
    return dict(out, lo=lo, hi=hi)


def _next(doc: dict, run: dict, end: str):
    """(the face met at that end of ``run``, the corner — ``DP.meet``):
    a room's corner, or an outer one the room goes round. None: none."""
    from . import walls as W
    leg, by = run["leg"], run[end + "_by"]
    if leg.kind != "line":
        return None
    mine = [w for w in doc.get("walls") or []
            if w["level"] == run["w"]["level"] and w["id"] != run["w"]["id"]
            and w.get("kind", "line") == "line" and W.why_not(w) is None]
    if by is not None:
        mine = [w for w in mine if w["id"] == by]
    for w in mine:
        for side in (1.0, -1.0):
            two = DP.Leg(W.centre(w), float(w["t"]) / 2, side)
            c = DP.meet(leg, two) if end == "hi" else DP.meet(two, leg)
            if c is None or (c[2] > 0) != (by is not None):
                continue
            here, there = (c[0], c[1]) if end == "hi" else (c[1], c[0])
            y = there + (0.05 if end == "hi" else -0.05)
            if abs(here - run[end]) > 0.05 or not 0.0 <= y <= two.L:
                continue
            got = _run(doc, w, side, y)
            far = got["hi"] - there if end == "hi" else there - got["lo"]
            if far >= CORNER_LEG:
                return got, c
    return None


def _beside(doc: dict, run: dict, a: float, b: float, lo: float, hi: float,
            but=()) -> tuple:
    """``lo``, ``hi`` half way to the openings beside ``a``..``b``."""
    for x in doc.get("openings") or []:
        if x["wall"] != run["w"]["id"] or x["id"] in but:
            continue
        p = _x_of(run, float(x["pos"]))
        p, q = p - float(x["w"]) / 2, p + float(x["w"]) / 2
        mid = (a + b) / 2
        if q <= mid:
            lo = max(lo, (q + a) / 2)
        elif p >= mid:
            hi = min(hi, (p + b) / 2)
    return lo, hi


def _x_of(run: dict, pos: float) -> float:
    """A place along the wall's centre line → along its face, the room's
    way round."""
    leg = run["leg"]
    return pos * leg.k if run["side"] > 0 else leg.L - pos * leg.k


CORNER_LEG = 0.40          # m: a face shorter than this: no going round


def place(r: dict, doc: dict, info: dict) -> dict | None:
    """Where it hangs: ``legs`` — the wall's face at the room's side, two
    of them round a ``corner`` (``drapepath``) — and, along them (``x``,
    unfolded): the opening or the stretch it covers (s0, s1), what is free
    for it (lo, hi); heights: floor, ceil, sill, head; ``half`` the wall's
    half thickness, ``proud`` what stands out of the face round the opening
    (its trim, its inner sill); ``ops`` the openings it covers. None:
    gone."""
    from shapely.geometry import Point, Polygon

    from . import trim as TR
    from . import walls as W
    o, w, pos = stands(r, doc)
    if w is None or w["level"] not in info or W.why_not(w) is not None:
        return None
    li = info[w["level"]]
    along = span_of(r) != "window"
    turn = None                # (the end it turns at, the face, the corner…)
    if o is not None and o.get("corner"):
        from . import cornerwin as CW
        if CW.wanted(o):
            mine = [x for x in doc["walls"] if x["level"] == w["level"]]
            o = CW.resolve(mine, W.corners(mine)[1], [o])[0].get(o["id"], o)
            pos = float(o["pos"])
    side = _side_of(r, w)
    run = {"leg": DP.Leg(W.centre(w), float(w["t"]) / 2, side), "side": side}
    x = _x_of(run, pos)
    if along:
        x = min(max(x, 0.06), run["leg"].L - 0.06)
    run = _run(doc, w, side, x)
    lo, hi = run["lo"], run["hi"]
    if along:
        s0, s1 = lo, hi
        if span_of(r) == "corner":       # (the corner nearer to the click)
            for _d, e in sorted((abs(run[e] - x), e) for e in ("lo", "hi")):
                got = _next(doc, run, e)
                if got is not None:
                    turn = (e, *got, None)
                    break
    else:
        s0, s1 = x - float(o["w"]) / 2, x + float(o["w"]) / 2
        c = o.get("_corner")
        if c is not None:
            e = "hi" if (c["dh"] > 0) == (side > 0) else "lo"
            got = _next(doc, run, e)
            j = _x_of(run, c["s_jh"])
            s0, s1 = (j, run["hi"]) if e == "hi" else (run["lo"], j)
            if got is not None and got[0]["w"]["id"] == c["other"]["id"]:
                turn = (e, *got, _x_of(got[0], c["s_jo"]))
        lo, hi = _beside(doc, run, s0, s1, lo, hi, (o["id"],))
        lo, hi = min(lo, s0), max(hi, s1)     # (never less than its opening)

    legs, corner = [run], None
    if turn is not None:
        e, two, corner, jamb = turn
        x0, y0, _a = corner
        if e == "hi":                         # this wall, then the other
            legs, far = [run, two], two["hi"]
            if not along:
                _l, far = _beside(doc, two, y0, jamb, -1e9, far, (o["id"],))
                s1 = x0 + jamb - y0
            hi = x0 + far - y0
            if not along:
                hi = max(hi, s1)
        else:                                 # the other, then this one
            legs, far = [two, run], two["lo"]
            k = x0 - y0                       # (this wall's, unfolded)
            s1, hi = s1 + k, hi + k
            if not along:
                far, _h = _beside(doc, two, jamb, x0, far, 1e9, (o["id"],))
                s0 = jamb
                far = min(far, s0)
            lo = far
        if along:
            s0, s1 = lo, hi

    def own(i, a, b):                         # (each leg's, in its measure)
        if corner is None:
            return a, b
        x0, y0 = corner[0], corner[1]
        return (a, min(b, x0)) if i == 0 else (max(a - x0 + y0, y0),
                                               b - x0 + y0)
    if along:
        a = min(float(opt(r, "endr")), max(hi - lo - CORNER_LEG, 0.0))
        b = min(float(opt(r, "endl")), max(hi - lo - CORNER_LEG - a, 0.0))
        s0, s1 = lo + a, hi - b
        if corner is not None:                # (still round the corner)
            s0 = min(s0, corner[0] - CORNER_LEG)
            s1 = max(s1, corner[0] + CORNER_LEG)
    ops = [] if along else [o]
    floor = li["z0"] + W.opening_lift(w)
    top = li["under"]
    front, beside, mids = [], [], []
    ext = 0.0 if along else max(float(opt(r, "ext")), 0.10)
    for i, g in enumerate(legs):
        a, b = own(i, max(s0 - ext, lo), min(s1 + ext, hi))
        mids.append(g["leg"].at((a + b) / 2, OFF_WALL))
        if along:
            ops += [q for q in doc.get("openings") or []
                    if q["wall"] == g["w"]["id"]
                    and a < _x_of(g, float(q["pos"])) < b]
        # the ceiling: what is over the level, the wall's own top when it
        # stops lower
        try:
            if g["w"].get("top"):
                p, q = own(i, s0, s1)
                if g["side"] < 0:
                    p, q = g["leg"].L - q, g["leg"].L - p
                k = g["leg"].k
                top = min(top, li["z0"] + W.top_low(
                    g["w"], max(p / k, 0.0), max(q / k, 0.0)))
            elif g["w"].get("height", "level") != "level":
                top = min(top, li["z0"] + float(g["w"]["height"]))
        except (TypeError, ValueError, KeyError):
            pass
        f, bs = _ledges(doc, w["level"], li, g["leg"], a, b)
        front += f
        k = 0.0 if i == 0 else corner[0] - corner[1]
        for z0, z1, p, q in bs:               # (not the corner's own)
            m = (p + q) / 2
            if corner is None or (m < corner[0] - 0.12 if i == 0
                                  else m > corner[1] + 0.12):
                beside.append((z0, z1, p + k, q + k))
    for e in doc.get("structure") or []:      # …a ceiling drawn there
        if e.get("type") == "slab" and e.get("ceiling") \
                and e.get("level") == w["level"] \
                and len(e.get("corners") or ()) >= 3:
            z = li["z0"] + float(e.get("ch", 2.60))
            if z < top:
                p = Polygon([c[:2] for c in e["corners"]]).buffer(0.02)
                if any(p.contains(Point(m)) for m in mids):
                    top = z
    fceil = _fceilings(doc, w["level"], info, mids)
    if ops:
        sill = floor + min(float(q.get("sill", 0.0)) for q in ops)
        head = floor + max(float(q.get("sill", 0.0)) + float(q["h"])
                           for q in ops)
    else:
        sill, head = floor, min(floor + 2.10, top - 0.10)
    ceil = max(top, head + 0.03)

    proud = 0.0
    inner = "in" if r.get("room") != "out" else "out"
    for q in ops:
        try:
            k = TR.host_opts(q)
            if k.get("op_trim") in (inner, "both"):
                proud = max(proud, float(k.get("op_trim_d") or 0.0))
            if k.get("op_sill_k") == "stone" \
                    and k.get("op_sill_side") == inner:
                proud = max(proud, float(k.get("op_sill_d") or 0.0))
        except Exception:  # noqa: BLE001 — a plain opening
            continue
    if not is_blind(r):                       # the blinds it hangs before
        by = {q["id"]: q for q in ops}
        half = float(w["t"]) / 2
        for e in doc.get("structure") or []:
            if e.get("type") == "drapery" and e.get("op") in by \
                    and is_blind(e) and (e.get("room") or "in") == inner:
                q = by[e["op"]]
                z = floor + float(q.get("sill", 0.0))
                front.append((z, z + float(q["h"]),
                              _out(e, q, half, proud)))
    u, n = legs[0]["leg"].ways(0.0)
    return {"front": front, "beside": beside,
            "o": legs[0]["leg"].at(0.0), "u": u, "n": n, "s0": s0, "s1": s1,
            "lo": lo, "hi": hi, "floor": floor, "ceil": ceil, "sill": sill,
            "head": head, "half": float(w["t"]) / 2, "proud": proud,
            "wall": w, "opening": o, "along": along, "ops": ops,
            "legs": legs, "corner": corner, "fceil": fceil}


_FIELDS: dict = {}          # a feature ceiling's field, by its spec


def _fceilings(doc: dict, lid: str, info: dict, mids: list) -> list:
    """[(plan polygon, z)…]: how a FEATURE CEILING over the curtain is seen
    from below (``ceilings.field``) — it stops under it, or goes up into
    its curtain pocket (forros F3, 21/12/2026: it ran through a dropped
    border)."""
    import json

    from shapely.geometry import Point, Polygon

    from . import ceilings as CE
    out = []
    for e in doc.get("structure") or []:
        if e.get("type") != CE.TYPE or e.get("level") != lid:
            continue
        try:
            spec = CE.spec_at(e, doc, info)
            if spec is None or not any(
                    Polygon(spec["outline"]).buffer(0.05).contains(Point(m))
                    for m in mids):
                continue
            key = json.dumps(spec, sort_keys=True, default=str)
            got = _FIELDS.get(key)
            if got is None:
                if len(_FIELDS) > 24:
                    _FIELDS.clear()
                got = _FIELDS[key] = [(p, z) for p, z, _m, _s, who
                                      in CE.field(spec)[0] if who != -2]
            out += got
        except Exception:  # noqa: BLE001 — a shape refused: not over it
            continue
    return out


def _under_fceiling(at: dict, path, s0: float, s1: float, t0: float,
                    t1: float):
    """The lowest a feature ceiling is over the band ``t0``…``t1`` off the
    wall, ``s0``…``s1`` along it — None: none over it."""
    fc = at.get("fceil")
    if not fc or path is None or s1 - s0 < 1e-3:
        return None
    from shapely.geometry import Polygon
    n = 2 if path.straight else 16
    ss = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
    band = Polygon([path.at(s, t0) for s in ss]
                   + [path.at(s, t1) for s in reversed(ss)]).buffer(0)
    zs = [z for p, z in fc if p.intersects(band)
          and p.intersection(band).area > 1e-6]
    return min(zs) if zs else None


def in_reveal(r: dict, at: dict) -> bool:
    """A blind hung inside the reveal: asked, or it fits there."""
    m = opt(r, "mount")
    return m == "in" or (m == "auto"
                         and at["half"] - FRAME_OFF >= _body(r)[0])


def hung(r: dict, at: dict) -> dict:
    """Where the whole thing hangs: s0, s1 (with its rod's ends), z0, z1,
    ``t`` (the first cloth's middle off the wall), ``under``: a moulding
    keeps it off the ceiling.

    A CORNICE (his test, 16/12/2026): a curtain that went up to the
    ceiling ran through it. By itself it now hangs right UNDER it; set far
    enough off the wall to pass before it, it goes up to the ceiling; at a
    height asked for, it stands clear of it. A baseboard, a chair rail, a
    trim behind the cloth: it stands clear of them too."""
    blind = is_blind(r)
    lo, hi = at["lo"], at["hi"]
    legs = [g["leg"] for g in at.get("legs") or ()]
    if blind:
        if in_reveal(r, at):
            near = 0.001 if r.get("kind") == "shutters" else 0.005
            return {"s0": at["s0"] + near, "s1": at["s1"] - near,
                    "z0": max(at["sill"], at["floor"]) + 0.006,
                    "z1": at["head"] - (0.001 if near < 0.005 else 0.003),
                    "t": 0.0, "under": False,
                    "path": DP.Path(legs[:1]) if legs else None}
        half = float(opt(r, "slat")) / 2
        deep = {"venetian": half + 0.004, "alu": max(half, 0.014) + 0.003,
                "roman": 0.015, "honeycomb": 0.018,
                "shutters": 0.037}.get(r.get("kind"), 0.029)
        ext, off = BLIND_PAST, deep + 0.005
        z0 = at["sill"] - BLIND_PAST \
            if at["sill"] - at["floor"] > 0.10 else at["floor"] + 0.01
        z1 = min(at["head"] + 0.10, at["ceil"] - TOP_GAP)
        fixed = False
    else:
        ext, off = float(opt(r, "ext")), float(opt(r, "off"))
        if at.get("along"):
            ext = 0.0
        deep = _deep(r, at)
        z0 = at["floor"] + float(opt(r, "gap"))
        top = opt(r, "top")
        fixed = False
        raised = at["sill"] - at["floor"] > 0.30
        if r.get("kind") == "cafe":
            if raised:
                z0 = at["sill"] - 0.06
            z1 = at["sill"] + (at["head"] - at["sill"]) \
                * float(opt(r, "cover"))
            fixed = True
        elif top == "above":
            z1 = at["head"] + float(opt(r, "above"))
        elif top == "height":
            z1 = at["floor"] + float(opt(r, "zt"))
            fixed = True
        else:
            z1 = at["ceil"]
        if opt(r, "bottom") == "sill" and raised \
                and r.get("kind") != "cafe":
            z0 = at["sill"] - 0.15
        z1 = min(z1, at["ceil"] - (0.05 if rail_of(r) == "rod"
                                   and pelmet_of(r) == "none" else TOP_GAP))
    # (before what stands out: enough for half its folds)
    t = max(off, at["proud"] + CLEAR * 0.5 + deep) if not blind \
        else off + at["proud"]
    under = False
    for foot, top_, out in at.get("front") or ():
        if top_ <= z0 + 1e-6 or foot >= z1 - 1e-6:
            continue
        need = out + CLEAR + deep
        if need <= t + 1e-6:
            continue
        if not fixed and foot - 0.004 >= at["head"] + 0.04 \
                and foot > z0 + 0.5:
            z1, under = min(z1, foot - 0.004), True
    for foot, top_, out in at.get("front") or ():
        if top_ > z0 + 1e-6 and foot < z1 - 1e-6:
            t = max(t, out + CLEAR + deep)
    for foot, top_, a, b in at.get("beside") or ():
        if top_ > z0 + 1e-6 and foot < z1 - 1e-6:
            if b <= at["s0"] or at.get("along") \
                    and a + b < at["s0"] + at["s1"]:
                lo = max(lo, b + SIDE_GAP / 2)
            elif a >= at["s1"] or at.get("along"):
                hi = min(hi, a - SIDE_GAP / 2)
    s0, s1 = max(at["s0"] - ext, lo), min(at["s1"] + ext, hi)
    path = None
    if legs:
        corner = at.get("corner")
        path = DP.Path(legs, corner, t, deep + _past(r),
                       min(corner[0] - s0, s1 - corner[0]) * 0.95
                       if corner else 0.0)
        s0, s1, lo, hi = (path.s_of(v) for v in (s0, s1, lo, hi))
    # a feature ceiling over it: under it — up into its pocket
    # (its folds' reach, exact: a cloth that fits the pocket goes in)
    cz = _under_fceiling(at, path, s0, s1, max(t - deep, 0.002), t + deep)
    if cz is not None:
        z1 = min(z1, cz - (0.05 if not blind and rail_of(r) == "rod"
                           and pelmet_of(r) == "none" else TOP_GAP))
    return {"s0": s0, "s1": s1, "z0": z0, "z1": max(z1, z0 + 0.30), "t": t,
            "under": under, "lo": lo, "hi": hi, "path": path}


def _past(r: dict) -> float:
    """What hangs before its first cloth: the second one, the pelmet."""
    two = APART + 2 * (DEEPER.get(head_of(r), DEEP) - DEEP) \
        if r.get("kind") == "double" else 0.0
    return two + {"box": 0.035, "valance": 0.085}.get(pelmet_of(r), 0.0)


def parts_of(r: dict, at: dict) -> list:
    """[(record, place, its first blind's number)] — one thing; what can't
    go round a corner (a blind, flat panels): one on each wall, meeting
    there."""
    if at.get("corner") is None or not (is_blind(r)
                                        or r.get("kind") == "panel"):
        return [(r, at, 0)]
    x0, y0, turn = at["corner"]
    tan = math.tan(turn / 2)
    need = _body(r)[0]
    out, first = [], 0
    for i, g in enumerate(at["legs"]):
        k = 0.0 if i == 0 else x0 - y0
        sub = dict(at, legs=[g], corner=None, half=float(g["w"]["t"]) / 2,
                   beside=[(p, q, a - k, b - k) for p, q, a, b
                           in at["beside"] if ((a + b) / 2 > x0) == (i == 1)])
        if i == 0:
            sub["s1"] = sub["hi"] = x0
        else:
            sub.update(s0=y0, lo=y0, s1=at["s1"] - k, hi=at["hi"] - k)
        if is_blind(r) and in_reveal(r, sub):
            t, d = _body(r)[1], need / 2
        else:
            t = hung(r, sub)["t"]
            d = (need / 2 if is_blind(r) else _deep(r, sub)) + 0.004
        one = r
        if i == 0:
            sub["s1"] = sub["hi"] = x0 - t * tan - d
        else:
            sub["s0"] = sub["lo"] = y0 + t * tan + d
        if r.get("kind") == "panel":
            one = dict(r, leaves="one", stack="left" if i else "right")
        n = units_of(r, sub["s1"] - sub["s0"])
        if r.get("opens"):
            one = dict(one, opens=r["opens"][first:first + n])
        out.append((one, sub, first))
        first += n
    return out


def span(r: dict, at: dict) -> tuple:
    """(s0, s1, z0, z1): what it covers closed, with its track."""
    h = hung(r, at)
    return h["s0"], h["s1"], h["z0"], h["z1"]


def leaves_of(r: dict, at: dict) -> int:
    k = opt(r, "leaves")
    if k == "auto":
        return 1 if at["s1"] - at["s0"] <= ONE_LEAF + 1e-6 else 2
    return 1 if k == "one" else 2


def _seed(r: dict) -> int:
    """Its own unevenness — the same at every rebuild."""
    return sum((i + 1) * ord(c) for i, c in enumerate(
        str(r.get("op") or r.get("wall"))))


def _cloths(r: dict, t: float) -> list:
    """The cloths of a curtain, from the wall out: [(t, colour, opacity,
    opened)]."""
    main = COLORS.get(opt(r, "color"), COLORS["linen"])
    opened = float(opt(r, "opened"))
    kind = r.get("kind")
    if kind == "double":
        cloth = (main, 1.0, opened)
        voile = (COLORS.get(opt(r, "scolor"), COLORS["white"]), D.SHEER,
                 float(opt(r, "sopen")))
        first, last = (cloth, voile) if opt(r, "sheer") == "front" \
            else (voile, cloth)
        apart = APART + 2 * (DEEPER.get(head_of(r), DEEP) - DEEP)
        return [(t, *first), (t + apart, *last)]
    sheer = kind == "sheer" or (kind != "blackout"
                                and opt(r, "cloth") == "sheer")
    return [(t, main, D.SHEER if sheer else 1.0, opened)]


def _boxed(r: dict, h: dict, front: float, hangs: bool) -> tuple:
    """Its pelmet, before ``front``: (faces, s0, s1, z1 of what hangs in
    it)."""
    box = pelmet_of(r)
    s0, s1, z0, z1 = h["s0"], h["s1"], h["z0"], h["z1"]
    if box == "none":
        return [], s0, s1, z1
    c = opt(r, "boxc")
    own = COLORS.get(opt(r, "color"), COLORS["linen"])
    low = max(z1 - float(opt(r, "boxh")), z0 + 0.10)
    front += 0.035 if box == "box" else 0.085
    # (a box goes a little past the cloth — not into the wall beside)
    a, b = max(s0 - 0.05, h["lo"]), min(s1 + 0.05, h["hi"])
    s0, s1 = max(s0, a + 0.03), min(s1, b - 0.03)
    if box == "box":
        out = H.pelmet(a, b, 0.0, front, low, z1,
                       own if c == "fabric" else BOXES.get(
                           c, BOXES["white"]), lid=hangs)
    else:
        out = H.valance(a, b, 0.0, front, low, z1, own, seed=_seed(r))
    return out, s0, s1, z1 - 0.020


def cover_of(r: dict, at: dict) -> tuple:
    """(what its first leaf covers now, gathered, shut, its edge's s at the
    gathered side, the way it opens)."""
    h = hung(r, at)
    n = leaves_of(r, at)
    flip = n == 1 and opt(r, "stack") == "left"
    W = (h["s1"] - h["s0"] - 0.02) / n
    opened, kind = float(opt(r, "opened")), r.get("kind")
    if kind == "vertical":
        f = (lambda o: B.vertical_cover(W, o, float(opt(r, "slat"))))
    elif kind == "panel":
        f = (lambda o: B.panel_cover(W, o, float(opt(r, "wide"))))
    else:
        cloth = W * float(opt(r, "full"))
        f = (lambda o: min(D.stacked(cloth), W) if o == 1.0
             else D.drawn(W, o, cloth))
    return (f(opened), f(1.0), W, h["s1"] - 0.01 if flip else h["s0"] + 0.01,
            -1.0 if flip else 1.0)


def _drop(r: dict, at: dict) -> list:
    """A vertical blind, a panel track."""
    h = hung(r, at)
    z0, t = h["z0"], h["t"]
    hangs = h["z1"] < at["ceil"] - 0.02
    out, s0, s1, z1 = _boxed(r, h, t + _deep(r, at), hangs)
    metal = TRACKS.get(opt(r, "track"), TRACKS["white"])
    color = COLORS.get(opt(r, "color"), COLORS["linen"])
    opacity = D.SHEER if opt(r, "cloth") == "sheer" else 1.0
    opened, n = float(opt(r, "opened")), leaves_of(r, at)
    flip = n == 1 and opt(r, "stack") == "left"
    a, b = s0 + 0.01, s1 - 0.01
    W = (b - a) / n
    legs = [(b, a)] if flip else [(a, a + W)]
    if n == 2:
        legs.append((b, b - W))
    if hangs and pelmet_of(r) == "none":
        out += D.arms(s0, s1, 0.0, t, z1, metal)
    if r["kind"] == "vertical":
        out += B.vertical_rail(s0, s1, z0, z1, t, metal, left=not flip)
        for p, q in legs:
            out += B.vertical(p, q, z0, z1, t, color, opacity,
                              float(opt(r, "slat")), float(opt(r, "tilt")),
                              opened, metal)
        return out
    wide = float(opt(r, "wide"))
    out += B.panel_rail(s0, s1, z1, t, B.panels_of(W, wide)[0], metal)
    strips = SLATS.get(opt(r, "slatc")) if opt(r, "strips") == "yes" else None
    for p, q in legs:
        out += B.panel(p, q, z0, z1, t, color, opacity, opened, wide, metal,
                       strips)
    return out


def _blind(r: dict, at: dict) -> list:
    """One that goes up — as many side by side as it takes — or shutters."""
    h = hung(r, at)
    s0, s1, z0, z1 = h["s0"], h["s1"], h["z0"], h["z1"]
    kind, inside = r["kind"], in_reveal(r, at)
    need, axis, reach = _body(r)
    t = h["t"]
    if inside:                     # (asked for in a thin wall: part out)
        t = max(axis, axis + need + 0.001 - (at["half"] - FRAME_OFF))
    metal = TRACKS.get(opt(r, "track"), TRACKS["white"])
    slat, tilt = float(opt(r, "slat")), float(opt(r, "tilt"))
    color = SLATS.get(opt(r, "slatc"), SLATS["white"]) if kind in SLATTED \
        else COLORS.get(opt(r, "color"), COLORS["white"])
    if kind == "shutters":
        return B.shutters(s0, s1, z0, z1, t, color, slat, tilt,
                          float(opt(r, "opened")))
    out = []
    if pelmet_of(r) == "box":
        c = opt(r, "boxc")
        paint = color if c == "fabric" else BOXES.get(c, BOXES["white"])
        low = max(z1 - float(opt(r, "boxh")), z0 + 0.05)
        if inside:                 # its front alone, between the two sides
            out += D.box(s0, s1, t + reach + 0.002, t + reach + 0.014, low,
                         z1, "pelmet", paint)
        else:
            a, b = max(s0 - 0.022, h["lo"]), min(s1 + 0.022, h["hi"])
            s0, s1 = max(s0, a + 0.02), min(s1, b - 0.02)
            out += H.pelmet(a, b, at["proud"], t + reach + 0.020, low, z1,
                            paint)
            z1 -= 0.020
    n = units_of(r, s1 - s0)
    W = (s1 - s0 - (n - 1) * BETWEEN) / n
    sheer = 0.72 if opt(r, "cloth") == "sheer" else 1.0
    for i, opened in enumerate(opens_of(r, n)):
        a = s0 + i * (W + BETWEEN)
        b = a + W
        if kind in ("venetian", "alu"):
            out += B.venetian(a, b, z0, z1, t, color, slat, tilt, opened,
                              kind == "venetian", opt(r, "ladder")
                              if kind == "venetian" else "cord")
        elif kind == "roman":
            out += B.roman(a, b, z0, z1, t, color, sheer, opened)
        elif kind == "honeycomb":
            out += B.honeycomb(a, b, z0, z1, t, color, sheer, opened, metal)
        elif kind == "dual":
            out += B.dual(a, b, z0, z1, t, color, opened, tilt, metal)
        else:
            out += D.roller(a, b, z0, z1, t, color, opened, metal=metal,
                            opacity=sheer)
    return out


def _curtain(r: dict, at: dict) -> list:
    """A curtain — its cloths, its rod or track, its box."""
    h = hung(r, at)
    s0, s1, z0, z1, t = h["s0"], h["s1"], h["z0"], h["z1"], h["t"]
    metal = TRACKS.get(opt(r, "track"), TRACKS["white"])
    head, rail, box = head_of(r), rail_of(r), pelmet_of(r)
    n, full, seed = leaves_of(r, at), float(opt(r, "full")), _seed(r)
    cloths = _cloths(r, t)
    deep = DEEPER.get(head, DEEP)
    hangs = z1 < at["ceil"] - 0.02         # held by the wall, not above
    out, s0, s1, z1 = _boxed(r, h, cloths[-1][0] + deep, hangs)
    ends = (s0 - h["lo"], h["hi"] - s1)
    for k, (tk, color, opacity, opened) in enumerate(cloths):
        if rail == "rod":
            zr = z1 - H.ROD_TOP
            a, b = s0 + H.INSET, s1 - H.INSET
            fin = opt(r, "finial") if box == "none" else "cap"
            out += H.rod(s0, s1, tk, zr, metal, fin, ends)
            if k == 0 or hangs:
                out += H.rod_arms(s0, s1, 0.0, tk, zr, metal)
            z = zr + H.TOP_AT.get(head, -H.RING)
        else:
            a, b = s0 + 0.01, s1 - 0.01
            out += D.track(s0, s1, tk, z1, metal)
            if hangs and (box == "none"):
                out += D.arms(s0, s1, 0.0, tk, z1, metal)
            z = z1 - D.TRACK
        W = (b - a) / n
        cloth = W * full
        w = D.drawn(W, opened, cloth)
        flip = n == 1 and opt(r, "stack") == "left"
        legs = [(b, b - w)] if flip else [(a, a + w)]
        if n == 2:
            legs.append((b, b - w))
        for j, (p, q) in enumerate(legs):
            sd = seed + 7 * k + j
            if r.get("kind") == "tied":
                fs, marks, tie = H.tied_leaf(
                    p, p + (W if q > p else -W), tk, z0, z, cloth, color,
                    opacity, head, float(opt(r, "tieh")), sd)
                fs += H.tie_band(tie, 0.0, tuple(x * 0.82 for x in color),
                                 metal, p + (0.012 if q > p else -0.012))
            elif head == "wave":
                # (as drawn since C0: lighter than a lofted one)
                fs, marks = D.leaf(p, q, tk, z0, z, cloth, color, opacity,
                                   seed=sd), []
            else:
                fs, marks = H.leaf(p, q, tk, z0, z, cloth, color, opacity,
                                   head, sd)
            out += fs
            if rail != "rod":
                continue
            if head == "eyelet" and r.get("kind") != "tied":
                out += H.eyelets(marks, tk, zr, metal)
            elif head == "tab":
                out += H.tabs(marks, tk, zr, z + 0.002, color, opacity)
            elif head != "pocket":
                out += H.rings(marks, tk, zr, metal, z)
    return out


def local(r: dict, at: dict) -> list:
    """Its faces in its own frame (s, t, z)."""
    if is_blind(r):
        return _blind(r, at)
    return _drop(r, at) if is_drop(r) else _curtain(r, at)


#: HOW EACH PIECE RENDERS (C6, 18/12/2026). A plain colour leaves the
#: host to guess a material's finish (core/finish.py), and a see-through
#: one it takes for GLASS: a voile rendered as a solid pane that bent the
#: light and mirrored the sky (his render: the curtain behind it looked
#: like plastic). Named, a piece says what it is — the host's own «Curtain»
#: (light shines through), «Cloth» (matte, its fibres' sheen) and so on;
#: in Twinmotion, a name to swap for its own fabrics.
LOOKS = {"Voile": "curtain", "Cloth": "fabric", "Slats": "satin",
         "Metal": "metal", "Hardware": "satin"}
#: the pieces of a track, a rod and their fittings
HARDWARE = ("track", "rail", "rod", "ring", "bracket", "finial", "hook",
            "bar")
_WOODS = ("birch", "oak", "honey", "cherry", "walnut", "wenge")
_METALS = ("silver", "brass", "bronze")


def _key(palette: dict, c) -> str | None:
    """The palette's name for colour ``c`` — None: not one of its."""
    c = tuple(round(float(v), 3) for v in tuple(c)[:3])
    return next((k for k, v in palette.items()
                 if tuple(round(x, 3) for x in v) == c), None)


def _hex(c) -> str:
    return "#" + "".join(f"{round(min(max(float(v), 0.0), 1.0) * 255):02x}"
                         for v in tuple(c)[:3])


def look(part: str, color, opacity: float = 1.0) -> str | None:
    """The material a piece wears in the model — «ArchXQ · Voile · White»
    — and so its finish in a render (``LOOKS``); None: as it was (a plain
    colour)."""
    from .materials import MAT_PREFIX
    if part == "fabric":
        role = "Voile" if opacity < 0.999 else "Cloth"
        k = _key(COLORS, color)
        return f"{MAT_PREFIX}{role} · {k.capitalize() if k else _hex(color)}"
    if part == "slat":
        k = _key(SLATS, color)
        if k is None:
            return None
        return f"{MAT_PREFIX}Slats · {k.capitalize()}"
    if part in HARDWARE:
        k = _key(TRACKS, color)
        if k is None:
            return None
        role = "Metal" if k in _METALS else "Hardware"
        return f"{MAT_PREFIX}{role} · {k.capitalize()}"
    return None


def finish_of(name: str) -> str | None:
    """The host's finish for one of ``look``'s names."""
    from .materials import MAT_PREFIX
    if not name or not name.startswith(MAT_PREFIX):
        return None
    return LOOKS.get(name[len(MAT_PREFIX):].split(" · ")[0])


def register_looks(scene, group) -> None:
    """Its pieces' named materials in the document's registry, each with its
    finish — once: a name already there is kept as it is (the finish the
    user chose for it in the host stays his)."""
    reg = getattr(scene, "materials", None)
    if not isinstance(reg, dict):
        return
    from core.materials import Material, register
    # its recipe: its colour (in its name) and its LEAST opacity — a
    # voile's hem is two layers (0.84), its body one (0.60): as many hem
    # faces as body ones, the body ~30 times the cloth
    seen: dict = {}
    for f in group.mesh.faces:
        name = f.attrs.get("mat")
        c = f.attrs.get("color")
        if not name or name in reg or c is None:
            continue
        op = f.attrs.get("opacity")
        op = 1.0 if op is None else round(float(op), 4)
        if name not in seen or op < seen[name][1]:
            seen[name] = (tuple(c)[:3], op)
    for name, (c, op) in seen.items():
        fin = finish_of(name)
        if fin is None:
            continue
        op = None if op >= 0.999 else op
        try:
            register(reg, Material(name, color=c, opacity=op, finish=fin))
        except Exception:  # noqa: BLE001 — the paint matters, not the name
            pass


def faces(r: dict, doc: dict, info: dict) -> list:
    """Its faces in the model, as ``compat.mesh_of`` takes them."""
    if why_not(r) is not None:
        return []
    at = place(r, doc, info)
    if at is None:
        return []
    out = []
    named = {}
    for one, sub, _i in parts_of(r, at):
        for f in DP.laid(local(one, sub), hung(one, sub)["path"]):
            c = tuple(f["color"])
            veil = f["opacity"] < 1.0
            attrs = {"back": True} if f["part"] in ("fabric", "ring") else {}
            key = (f["part"], c, veil)
            if key not in named:
                named[key] = look(f["part"], c, f["opacity"])
            if named[key]:
                attrs["mat"] = named[key]
            out.append({"loop": f["loop"], "holes": [],
                        "color": (*c, f["opacity"]) if veil else c,
                        "attrs": attrs, "cloth": f["soft"], "veil": veil})
    return out


def _frames(r: dict, at: dict) -> list:
    """[(its places along the track, its path, how far off the wall, its
    foot, its top)]."""
    out = []
    for one, sub, _i in parts_of(r, at):
        h = hung(one, sub)
        t = -0.005 if is_blind(r) and in_reveal(r, sub) else h["t"]
        ss = [h["s0"], *h["path"].cuts(h["s0"], h["s1"]), h["s1"]]
        out.append((ss, h["path"], t, h["z0"], h["z1"]))
    return out


def outline(r: dict, doc: dict, info: dict) -> list:
    """The frame it will fill, as lines in the model (the tool's preview)."""
    at = place(r, doc, info)
    if at is None:
        return []
    out = []
    for ss, path, t, z0, z1 in _frames(r, at):
        q = [path.at(s, t) for s in ss]
        for z in (z0, z1):
            out += [((*a, z), (*b, z)) for a, b in zip(q, q[1:])]
        out += [((*a, z0), (*a, z1)) for a in (q[0], q[-1])]
        if not is_blind(r) and at["corner"] is None \
                and leaves_of(r, at) == 2:
            m = path.at((ss[0] + ss[-1]) / 2, t)
            out.append(((*m, z0), (*m, z1)))
    return out


def quads(r: dict, doc: dict, info: dict) -> list:
    """The same as rectangles, 4 corners each (what a click meets)."""
    at = place(r, doc, info)
    if at is None:
        return []
    out = []
    for ss, path, t, z0, z1 in _frames(r, at):
        q = [path.at(s, t) for s in ss]
        out += [[(*a, z0), (*b, z0), (*b, z1), (*a, z1)]
                for a, b in zip(q, q[1:])]
    return out


def measures(r: dict, doc: dict, info: dict) -> list:
    """For the QUANTITIES (C5, 18/12/2026) — one for each wall it goes on:
    [{"blind": a blind / vertical / panels (else a curtain), "n": how many
    (blinds side by side: each), "w": one's width, "h": its drop, "track":
    its track's length, "cloth": a curtain's fabric (m², its cloths at their
    fullness)}] — as built: the size the maker is asked for."""
    if why_not(r) is not None:
        return []
    at = place(r, doc, info)
    if at is None:
        return []
    out = []
    for one, sub, _i in parts_of(r, at):
        h = hung(one, sub)
        L, drop = h["s1"] - h["s0"], h["z1"] - h["z0"]
        if L <= 0 or drop <= 0:
            continue
        if is_blind(one):
            n = units_of(one, L)
            w = (L - (n - 1) * BETWEEN) / n
            out.append({"blind": True, "n": n, "w": w, "h": drop,
                        "track": L, "cloth": 0.0})
            continue
        cloth = 0.0 if is_drop(one) else \
            L * float(opt(one, "full")) * drop * len(_cloths(one, h["t"]))
        out.append({"blind": is_drop(one), "n": 1, "w": L, "h": drop,
                    "track": L, "cloth": cloth})
    return out


#: ON A PLAN SHEET (C5, 18/12/2026): a curtain cut through at the plan's
#: height drew every fold filled — a black zigzag heavier than the walls.
#: Its symbol instead: a clean wave along its track (one for each cloth, as
#: far as it is drawn), a blind or panels a slim strip.
PLAN_WAVE = 0.16           # m: the wave's length, crest to crest
PLAN_AMP = 0.025           # m: how far it swings each side of its track
PLAN_LINE = 0.004          # m: the line's width (one face: nothing across)
PLAN_INK = (0.16, 0.17, 0.19)


def _plan_wave(a: float, b: float, t: float, z: float) -> list | None:
    """A wave's thin face (s, t, z) from ``a`` to ``b``, round ``t``: whole
    half waves, so that it starts and ends on its track."""
    lo, hi = min(a, b), max(a, b)
    if hi - lo < 0.02:
        return None
    n = max(1, round(2 * (hi - lo) / PLAN_WAVE))
    k = 8 * n
    ss = [lo + (hi - lo) * i / k for i in range(k + 1)]
    mid = [t + PLAN_AMP * math.sin(math.pi * n * i / k) for i in range(k + 1)]
    w = PLAN_LINE / 2
    return [(s, m - w, z) for s, m in zip(ss, mid)] + \
        [(s, m + w, z) for s, m in reversed(list(zip(ss, mid)))]


def plan_faces(r: dict, doc: dict, info: dict, cut: float) -> list | None:
    """Its symbol for a plan cut at ``cut``, as ``compat.mesh_of`` takes
    it — or None: nothing of it under the cut (the host leaves it out)."""
    if why_not(r) is not None:
        return None
    at = place(r, doc, info)
    if at is None:
        return None
    out = []
    for one, sub, _i in parts_of(r, at):
        h = hung(one, sub)
        if h["z0"] >= cut - 0.01 or h["path"] is None:
            continue
        z = min(h["z0"] + 0.002, cut - 0.02)
        loops = []
        if is_blind(one) or is_drop(one):
            need = _body(one)[0]
            mid = _body(one)[1] if is_blind(one) and in_reveal(one, sub) \
                else h["t"]
            half = max(0.008, min(need / 2, 0.03))
            loops.append([(h["s0"], mid - half, z), (h["s1"], mid - half, z),
                          (h["s1"], mid + half, z), (h["s0"], mid + half, z)])
        else:
            n = leaves_of(one, sub)
            if rail_of(one) == "rod":
                a, b = h["s0"] + H.INSET, h["s1"] - H.INSET
            else:
                a, b = h["s0"] + 0.01, h["s1"] - 0.01
            W = (b - a) / n
            flip = n == 1 and opt(one, "stack") == "left"
            for tk, _c, _o, opened in _cloths(one, h["t"]):
                w = W if one.get("kind") == "tied" else \
                    D.drawn(W, opened, W * float(opt(one, "full")))
                legs = [(b, b - w)] if flip else [(a, a + w)]
                if n == 2:
                    legs.append((b, b - w))
                loops += [lp for lp in (_plan_wave(p, q, tk, z)
                                        for p, q in legs) if lp]
        faces = [{"loop": lp, "color": PLAN_INK, "opacity": 1.0,
                  "part": "plan", "soft": False} for lp in loops]
        out += [{"loop": f["loop"], "holes": [], "color": PLAN_INK}
                for f in DP.laid(faces, h["path"])]
    return out or None


def _rooms(doc: dict, lid: str) -> list:
    from . import spaces as SP
    ws = [x for x in doc["walls"] if x["level"] == lid]
    return [q["poly"] for q in SP.found(ws + SP.closers(doc, lid))]


def _before(w: dict, pos: float, side: float, off: float) -> tuple:
    """The point ``off`` before a wall's face, at ``pos``."""
    from . import walls as W
    seg = W.centre(w)
    f = min(max(pos / max(seg.L, 1e-9), 0.0), 1.0)
    c, u = seg.at(f), seg.tangent(f)
    k = side * (float(w["t"]) / 2 + off)
    return c[0] - u[1] * k, c[1] + u[0] * k


def room_of(doc: dict, o: dict | None, w: dict, want: float = 0.0,
            pos: float | None = None) -> str:
    """The side it goes on — "in" / "out" (the wall's own inner face, the
    other one): the side with a ROOM; a room on both: the one clicked
    (``want``: ± along the wall's left normal); none: the inner face.
    ``o`` None: at ``pos`` along the wall."""
    from shapely.geometry import Point
    if pos is None:
        pos = float(o["pos"])
    inner = _side_of({}, w)
    try:
        rooms = _rooms(doc, w["level"])
        has = {k: any(q.contains(Point(_before(w, pos, k, 0.25)))
                      for q in rooms) for k in (1.0, -1.0)}
    except Exception:  # noqa: BLE001 — its own inner face
        return "in"
    if has[1.0] != has[-1.0]:
        side = 1.0 if has[1.0] else -1.0
    elif has[1.0] and abs(want) > 1e-9:
        side = 1.0 if want > 0 else -1.0
    else:
        side = inner
    return "in" if side == inner else "out"


def room_windows(doc: dict, w: dict, pos: float, room: str) -> list:
    """[(opening, "in" / "out")] — the windows of the room before that
    wall there, and its glass doors to the outside (a door to another
    room takes no curtain)."""
    from shapely.geometry import Point
    at = Point(_before(w, pos, _side_of({"room": room}, w), 0.25))
    rooms = _rooms(doc, w["level"])
    mine = next((q for q in rooms if q.contains(at)), None)
    walls = {x["id"]: x for x in doc["walls"] if x["level"] == w["level"]
             and x.get("kind", "line") == "line"}
    out = []
    for o in doc.get("openings") or []:
        h = walls.get(o["wall"])
        if h is None:
            continue
        for k in ("in", "out"):
            side = _side_of({"room": k}, h)
            p = Point(_before(h, float(o["pos"]), side, 0.25))
            if not (mine.contains(p) if mine is not None
                    else h is w and k == room):
                continue
            if o.get("kind") != "window":
                glass = o.get("op") == "shop" \
                    or o.get("leaf") in ("glass", "half", "pattern")
                q = Point(_before(h, float(o["pos"]), -side, 0.25))
                if o.get("kind") != "door" or not glass \
                        or any(x.contains(q) for x in rooms):
                    continue
            out.append((o, k))
            break
    return out


#: what belongs to its place, not to its model
PLACED = ("op", "span", "wall", "pos", "endl", "endr", "room", "level")


def wall_faces(doc: dict, lid: str, info: dict) -> list:
    """[(wall's id, side, its face, [4 corners…])] — every wall of the
    level as a click in 3D meets it, the curved ones too."""
    from . import walls as W
    li, out = info.get(lid), []
    if li is None:
        return out
    for w in doc.get("walls") or []:
        if w["level"] != lid or W.why_not(w) is not None:
            continue
        z0 = li["z0"] + W.opening_lift(w)
        z1 = li["under"] if w.get("height", "level") == "level" \
            else li["z0"] + float(w["height"])
        for side in (1.0, -1.0):
            leg = DP.Leg(W.centre(w), float(w["t"]) / 2, side)
            ss = [0.0, *[s for s in leg.cuts(0.0, leg.L)
                         if 1e-6 < s < leg.L - 1e-6], leg.L]
            q = [leg.at(s) for s in ss]
            out.append((w["id"], side, leg, [
                [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]
                for a, b in zip(q, q[1:])]))
    return out


def _nearest(doc: dict, wid: str, pos: float) -> str:
    """The opening nearest to a place along a wall, "": it has none."""
    near = [o for o in doc.get("openings") or [] if o["wall"] == wid]
    return min(near, key=lambda o: abs(float(o["pos"]) - pos))["id"] \
        if near else ""


def asked(doc: dict, opts: dict, target: tuple, want: float,
          info: dict) -> list:
    """The records a click asks for. ``target``: ("op", id) · ("wall", id,
    pos) · ("curtain", id, point) — one along a wall. ``opts["span"]``:
    "room" — one in each window of the room. [] : nothing to hang there."""
    o = dict(opts, type="drapery")
    span = o.pop("span", "window")
    single = is_blind(o) or o.get("kind") == "cafe"
    if span != "room" and single:
        span = "window"
    room = None
    if target[0] == "curtain":
        e = next((x for x in doc.get("structure") or []
                  if x["id"] == target[1]), None)
        if e is None:
            return []
        room = e.get("room") or "in"
        if span == "window" and not single:       # its model, where it is
            return [dict(o, **{k: e[k] for k in PLACED if k in e})]
        if span == "window":                      # the window behind it
            from . import walls as W
            at, best = place(e, doc, info), None
            for x in at["ops"] if at else ():
                w = next(g["w"] for g in at["legs"]
                         if g["w"]["id"] == x["wall"])
                p = W.centre(w)
                p = p.at(float(x["pos"]) / p.L)
                d = math.dist(p, target[2][:2])
                if best is None or d < best[0]:
                    best = (d, x["id"])
            if best is None:
                return []
            target, room = ("op", best[1]), None
        elif span == "room":
            target = ("wall", e["wall"], float(e.get("pos") or 0.0))
        else:
            return [dict(o, span=span, **{
                k: e[k] for k in PLACED if k in e and k != "span"})]
    mine = None
    if target[0] == "op":
        mine, w = host_of({"op": target[1]}, doc)
        pos = float(mine["pos"]) if mine else 0.0
    else:
        w = next((x for x in doc.get("walls") or []
                  if x["id"] == target[1]), None)
        pos = float(target[2])
    if w is None or span == "window" and mine is None:
        return []
    if room is None:
        room = room_of(doc, mine, w, want, pos)
    o.update(level=w["level"])
    if span == "window":
        return [dict(o, span="window", op=mine["id"], room=room)]
    if span == "room":
        got = [(x["id"], k) for x, k in room_windows(doc, w, pos, room)]
        if mine is not None and (mine["id"], room) not in got:
            got.insert(0, (mine["id"], room))     # (the one clicked: always)
        return [dict(o, span="window", op=i, room=k) for i, k in got]
    return [dict(o, span=span, wall=w["id"], pos=round(pos, 4), room=room,
                 op=mine["id"] if mine else _nearest(doc, w["id"], pos))]


def put(doc: dict, recs: list, info: dict, every: bool = False) -> tuple:
    """(the document with those curtains up, [the records still to add],
    how many took the place of one). One there already takes the new model;
    two never hang in one place: a curtain along a wall takes away the ones
    of the windows it covers, and a window's click on it gives it the model
    (``every``: each window was asked its own — it goes)."""
    els = list(doc.get("structure") or [])
    fresh, there = [], 0
    for rec in recs:
        mine = [e for e in els if e.get("type") == "drapery"
                and e.get("level") == rec["level"]]
        old = None
        if span_of(rec) == "window":
            old = next((e for e in mine if same_place(e, rec)), None)
            over = None
            if not is_blind(rec):
                key = (rec["op"], rec.get("room") or "in")
                over = next((e for e in mine if span_of(e) != "window"
                             and key in covers(e, doc, info)), None)
            if over is not None and (every or rec.get("kind") == "cafe"):
                els = [e for e in els if e is not over]
            elif over is not None and old is None:
                new = dict(over, **{k: v for k, v in rec.items()
                                    if k not in PLACED})
                els = [new if e is over else e for e in els]
                there += 1
                continue
        else:
            key = set(covers(rec, doc, info))
            mark = _stretch(rec, doc, info)
            gone = [e for e in mine if not is_blind(e) and (
                set(covers(e, doc, info)) & key if span_of(e) == "window"
                else _lap(_stretch(e, doc, info), mark))]
            old = next((e for e in gone if span_of(e) != "window"),
                       gone[0] if gone else None)
            els = [e for e in els if e is old
                   or not any(e is g for g in gone)]
        if old is not None:
            new = dict(old, **rec)
            els = [new if e is old else e for e in els]
            there += 1
        else:
            fresh.append(rec)
    return dict(doc, structure=els), fresh, there


def _stretch(r: dict, doc: dict, info: dict) -> list:
    """[(wall, side, from, to)] it hangs along."""
    at = place(r, doc, info)
    if at is None:
        return []
    out = []
    for i, g in enumerate(at["legs"]):
        a, b = at["s0"], at["s1"]
        if at["corner"] is not None:
            x0, y0, _t = at["corner"]
            a, b = (a, x0) if i == 0 else (y0, b - x0 + y0)
        out.append((g["w"]["id"], g["side"], a, b))
    return out


def _lap(a: list, b: list) -> bool:
    return any(w == v and s == t and min(q, n) - max(p, m) > 0.05
               for w, s, p, q in a for v, t, m, n in b)


def covers(r: dict, doc: dict, info: dict) -> list:
    """[(opening's id, "in" / "out")] behind it."""
    if span_of(r) == "window":
        return [(r.get("op"), r.get("room") or "in")]
    at = place(r, doc, info)
    if at is None:
        return []
    side = {g["w"]["id"]: "in" if g["side"] == _side_of({}, g["w"])
            else "out" for g in at["legs"]}
    return [(o["id"], side[o["wall"]]) for o in at["ops"]]


def tidy(doc: dict) -> dict:
    """``doc`` without the curtains whose opening (whose wall) is gone:
    nothing would show and nothing could pick them — and each one's place
    written plainly: along a wall, its wall and the place on it (it was a
    window's); a window's, its opening (it was along a wall: the nearest
    there). The same document when there is nothing to do."""
    ops = {o["id"]: o for o in doc.get("openings") or []}
    walls = {w["id"] for w in doc.get("walls") or []}
    out, same = [], True
    for e in doc.get("structure") or []:
        if e.get("type") != "drapery":
            out.append(e)
            continue
        o, new = ops.get(e.get("op")), e
        if span_of(e) != "window":
            if e.get("wall") not in walls:
                new = dict(e, wall=o["wall"], pos=float(o["pos"])) \
                    if o is not None else None
            else:                             # (its nearest window, known)
                i = _nearest(doc, e["wall"], float(e.get("pos") or 0.0))
                if i != (e.get("op") or ""):
                    new = dict(e, op=i)
        elif e.get("wall"):                   # (no longer along it)
            i = _nearest(doc, e["wall"], float(e.get("pos") or 0.0))
            if i:
                new = {k: v for k, v in e.items() if k not in ("wall",
                                                               "pos")}
                new.update(op=i, span="window")
            elif e["wall"] not in walls:
                new = None
            elif not is_blind(e) and e.get("kind") != "cafe":
                new = dict(e, span="wall")    # (no window there: as it was)
        elif o is None:
            new = None
        same = same and new is e
        if new is not None:
            out.append(new)
    return doc if same else dict(doc, structure=out)


def same_place(a: dict, b: dict) -> bool:
    """Two in one place: the same opening and side, both curtains or both
    blinds (a blind in the reveal and curtains over it live together) — or
    both along the same wall."""
    if is_blind(a) != is_blind(b) \
            or (a.get("room") or "in") != (b.get("room") or "in"):
        return False
    along = span_of(a) != "window"
    if along != (span_of(b) != "window"):
        return False
    if along:
        return bool(a.get("wall")) and a.get("wall") == b.get("wall") \
            and abs(float(a.get("pos") or 0) - float(b.get("pos") or 0)) < 0.5
    return a.get("op") == b.get("op") and bool(a.get("op"))
