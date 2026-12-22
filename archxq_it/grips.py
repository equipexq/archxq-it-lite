# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""On-screen GRIPS (PLANO_PEGAS.md — his OK 2026-10-13, «maravilhoso»).

With the host's Select tool and ONE ArchXQ element selected, small square
grips stand on it (blue; orange under the mouse). Drag one: the element
changes LIVE (as the library's bars — no undo step); let go: stored, one
Ctrl+Z. While it moves: the value shows by the grip, steps of 5 cm
(Shift = 1 cm), a typed number + Enter = that exact value, Esc = put back.
A click that is not on a grip is the host's, as ever.

A press and release on the same spot (no drag) CARRIES the grip, the
SketchUp way: it follows the mouse, a click puts it down — and typing a
number is easy then.

Phase 1, part 1: straight WALLS (2 ends — the corner's walls follow — and
an arrow across: the joined walls stretch, wallmove) and DOORS / WINDOWS
(sides = width, top = height, bottom = sill, centre = along the wall).

Each grip moves along its OWN axis (the wall's line, the vertical, the
wall's normal): the mouse is read on that axis's image on the screen — a
1-D projective map, solved from three points (exact in perspective too).
An axis seen end-on (the vertical in the plan) has no grip.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import QEvent, QObject, Qt

from . import paintlog
from . import walls as W

# (bigger, his ask 2026-10-15: while recording he missed them too often —
# the square ~45 % bigger, the arrow longer and much thicker, and both
# taken from further away)
HALF_PX = 6.5           # a grip's half side (px)
HOT_HALF_PX = 8.5
HIT_PX = 13             # a press this close to a grip takes it
ARROW_ARM = 16          # the arrow: half its shaft (px) …
ARROW_HEAD = 9          # … its heads' length
ARROW_HIT = 10          # a press this close to ANY part of an arrow takes it
MIN_PX_PER_M = 1.0      # under this on screen the axis can't be read
DRAG_PX = 4             # moved this far with the button down = a drag
STEP, FINE = 0.05, 0.01
TOL = W.JOIN_TOL        # ends this close = one corner (m), as the engine
MAGNET_PX = 12          # an end this near another wall / end sticks to it
PLANE_TOL = 0.05        # m: walls' centres this far apart = one plane
DOT = "#22a6c8"         # walledit's colours
HOT = "#e8742c"
OUTLINE = "#ffffff"
GUIDE = "#c2369b"       # a temporary alignment guide (SketchUp's magenta)


@dataclass
class Grip:
    key: str                    # a | b | across | left | right | top | bottom | pos
    p: tuple                    # its world point
    axis: tuple                 # the unit world direction it moves along
    base: float                 # the value it starts from
    mode: str = "size"          # size: an absolute value · move: a distance
    arrow: bool = False         # drawn as an arrow (a move across)
    tip: str = ""
    extra: dict = field(default_factory=dict)


# ---- the grips of an element ------------------------------------------------------------
def _unit2(v):
    L = math.hypot(v[0], v[1])
    return (v[0] / L, v[1] / L) if L > 1e-12 else (0.0, 0.0)


def straight(w: dict) -> bool:
    return w.get("kind", "line") == "line" and "a" in w and "b" in w


# ---- a wall BENT into an arc by its middle (idea #15, le duc — support #115,
# his go 23/11/2026): the straight wall's middle pulled out makes it an arc
# through its two ends; on a curved wall the same grip sets how far its
# middle stands off the line between its ends — 0: straight again.
BEND_TIP = ("Bend it — pull its middle out: an arc through its two ends "
            "(back to the line = straight), or type its radius (0 = "
            "straight)")


def bend_of(w: dict) -> float:
    """How far the middle of the line DRAWN stands off its chord, signed
    (+ to the LEFT of a → b); 0 for a straight wall."""
    if w.get("kind", "line") != "arc" or "a" not in w or "b" not in w:
        return 0.0
    a, b = w["a"], w["b"]
    L = math.dist(a, b)
    if L < 1e-9:
        return 0.0
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (-u[1], u[0])
    m = W.drawn(w).at(0.5)
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return (m[0] - mid[0]) * n[0] + (m[1] - mid[1]) * n[1]


def bend_why(w: dict, openings=()) -> str | None:
    """Why this wall can't be bent (None = it can): only a plain wall
    drawn as a line or an arc — never its doors / windows guessed."""
    if w.get("kind", "line") not in ("line", "arc") or "a" not in w:
        return "A round wall is bent by its radius, in its window"
    if w.get("cw") or w.get("gw"):
        return "A grid wall stays straight"
    if w.get("profile"):
        return "A wall with its own shape stays straight — «Back to " \
               "rectangle» in its Shape tab first"
    if W.top_of(w) is not None:
        return "A sloped or gable top stays straight — make its top flat " \
               "first"
    if w.get("clad") in ("battens", "lap"):
        # its boards' relief is made on a straight wall only (clad.py):
        # bent, it would lose them without a word
        return "A wall of boards stays straight — «Boards: Smooth» in its " \
               "window first"
    for o in openings:
        if o.get("wall") == w["id"]:
            return (f"«{o.get('name', 'An opening')}» is in this wall — a "
                    "curved wall takes no doors or windows yet: move or "
                    "delete it first")
    return None


def with_bend(w: dict, s: float) -> dict:
    """``w`` through its two ends, its middle ``s`` off the line between
    them (+ to the left of a → b) — at most a half circle; |s| under 5 mm:
    straight."""
    a, b = list(w["a"]), list(w["b"])
    L = math.dist(a, b)
    s = max(-L / 2, min(L / 2, float(s)))
    if abs(s) < 0.005 or L < 1e-9:
        out = {k: v for k, v in w.items() if k != "m"}
        out["kind"] = "line"
        return out
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (-u[1], u[0])
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return dict(w, kind="arc", m=[round(mid[0] + n[0] * s, 4),
                                  round(mid[1] + n[1] * s, 4)])


def _bend_grip(w: dict, z: float, at_s=None) -> Grip | None:
    """The bend grip: on the arc's middle (a curved wall), or on a straight
    wall's top a little off its middle (its middle holds the arrow across)."""
    from . import edition
    if edition.lite() or bend_why(w) is not None:
        return None
    a, b = tuple(w["a"]), tuple(w["b"])
    L = math.dist(a, b)
    if L < 0.30:
        return None
    u = _unit2((b[0] - a[0], b[1] - a[1]))
    n = (-u[1], u[0])
    if w.get("kind") == "arc":
        m = W.drawn(w).at(0.5)
    else:
        s = at_s if at_s is not None else L / 2 + min(0.40, L / 5)
        m = (a[0] + u[0] * s, a[1] + u[1] * s)
    return Grip("bend", (m[0], m[1], z), (n[0], n[1], 0.0), bend_of(w),
                tip=BEND_TIP, extra={"chord": L})


def wall_grips(w: dict, z0: float, top: float) -> list[Grip]:
    """A straight wall's: its two ends (the length) and an arrow across,
    on its top (seen in 3D, in the plan and in the elevations) — and its
    bend (a curved wall: only that one)."""
    if not straight(w):
        g = _bend_grip(w, z0 + top) if w.get("kind") == "arc" else None
        return [g] if g is not None else []
    a, b = tuple(w["a"]), tuple(w["b"])
    L = math.dist(a, b)
    if L < 1e-6:
        return []
    u = _unit2((b[0] - a[0], b[1] - a[1]))
    n = (-u[1], u[0])
    own = W.top_of(w)
    from .wallshape import profile_of, slice_at
    shp = profile_of(w)                 # its SHAPE (F2): edited in its tab

    def hz(s):                          # how high it is there (its own top)
        if shp is not None:
            sl = slice_at(shp, min(max(s * shp["L"] / L, 0.0), shp["L"]))
            return z0 + float(w.get("base", 0.0)) + (sl[-1][1] if sl
                                                     else 0.0)
        return z0 + (W.top_h(w, s) if own is not None else top)
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    out = [Grip("a", (a[0], a[1], hz(0.0)), (-u[0], -u[1], 0.0), L,
                tip="Its length — the corner's walls follow"),
           Grip("b", (b[0], b[1], hz(L)), (u[0], u[1], 0.0), L,
                tip="Its length — the corner's walls follow"),
           Grip("across", (m[0], m[1], hz(L / 2)), (n[0], n[1], 0.0), 0.0,
                "move", True, "Move it across — the walls joined to it "
                "stretch")]
    if w.get("cw") or shp is not None:
        return out
    if own is None:                     # (a flat top: it can be bent)
        s = L / 2 + min(0.40, L / 5)
        g = _bend_grip(w, hz(s), s)
        if g is not None:
            out.append(g)
    # its TOP (PLANO_PAREDE_TOPO, 2026-10-31): an arrow up at each end — a
    # flat wall dragged there becomes sloped — and a gable's ridge (up,
    # and along the wall); a little in from the ends (the length's grips)
    k = min(0.30, L / 4)
    tip = "Its height at this end — it slopes · Shift when you take it: " \
        "the joined wall's end goes too"
    for key, s in (("h0", k), ("h1", L - k)):
        end = 0.0 if key == "h0" else L
        out.append(Grip(key, (a[0] + u[0] * s, a[1] + u[1] * s, hz(s)),
                        (0.0, 0.0, 1.0), hz(end) - z0, arrow=True, tip=tip))
    if own is not None and own["kind"] == "gable":
        sp = own["at"] * L
        P = (a[0] + u[0] * sp, a[1] + u[1] * sp, z0 + own["hp"])
        out.append(Grip("hp", P, (0.0, 0.0, 1.0), own["hp"], arrow=True,
                        tip="Its ridge's height"))
        out.append(Grip("at", P, (u[0], u[1], 0.0), sp,
                        tip="Slide its ridge along it"))
    return out


def opening_grips(o: dict, w: dict, z0: float,
                  doc: dict | None = None) -> list[Grip]:
    """A door's / window's: its sides (width), its top (height), its
    bottom (sill — not a door's) and its centre (along the wall). A
    CORNER window (``doc`` given): ``corner_grips``."""
    if not straight(w):
        return []
    if doc is not None and o.get("corner"):
        got = corner_grips(o, w, z0, doc)
        if got is not None:
            return got
    seg = W.centre(w)
    u = seg.u
    pos, ow = float(o["pos"]), float(o["w"])
    sill, h = float(o.get("sill", 0.0)), float(o["h"])
    z0 += W.opening_lift(w)              # a raised wall: from its floor

    def at(s, z):
        return (seg.p0[0] + u[0] * s, seg.p0[1] + u[1] * s, z)
    zm = z0 + sill + h / 2
    out = [Grip("left", at(pos - ow / 2, zm), (-u[0], -u[1], 0.0), ow,
                tip="Its width"),
           Grip("right", at(pos + ow / 2, zm), (u[0], u[1], 0.0), ow,
                tip="Its width"),
           Grip("top", at(pos, z0 + sill + h), (0.0, 0.0, 1.0), h,
                tip="Its height")]
    if o["kind"] != "door":
        out.append(Grip("bottom", at(pos, z0 + sill), (0.0, 0.0, 1.0), sill,
                        tip="Its sill — the top stays"))
    out.append(Grip("pos", at(pos, zm), (u[0], u[1], 0.0), 0.0, "move",
                    tip="Slide it along its wall"))
    return out


def corner_grips(o: dict, w: dict, z0: float, doc: dict):
    """A corner window's (cornerwin.py, F2): its outer jamb on each wall —
    its width there, to the corner's OUTSIDE («left»/«right» on its wall,
    «w2» on the other) —, its top and its sill. No centre: the corner
    holds it. None: it doesn't turn now (a plain window's grips)."""
    from . import cornerwin as CW
    arms = CW.ghost([x for x in doc.get("walls") or []
                     if x.get("level") == w.get("level")], o)
    if len(arms) != 2:
        return None
    sill, h = float(o.get("sill", 0.0)), float(o["h"])
    z0 += W.opening_lift(w)
    zm = z0 + sill + h / 2
    out = []
    for (_w, seg, rec, end), key in zip(arms, (None, "w2")):
        u = seg.u
        if end == "hi":          # the corner at its high end: its jamb low
            s, ax = rec["pos"] - rec["w"] / 2, (-u[0], -u[1], 0.0)
            key = key or "left"
        else:
            s, ax = rec["pos"] + rec["w"] / 2, (u[0], u[1], 0.0)
            key = key or "right"
        out.append(Grip(key, (seg.p0[0] + u[0] * s, seg.p0[1] + u[1] * s,
                              zm), ax, rec["w"],
                        tip="Its width on this wall, to the corner's "
                            "outside" if key != "w2" else
                            "Its width on the other wall, to the corner's "
                            "outside"))
    _w, seg, rec, _e = arms[0]
    u = seg.u
    mid = (seg.p0[0] + u[0] * rec["pos"], seg.p0[1] + u[1] * rec["pos"])
    out.append(Grip("top", (mid[0], mid[1], z0 + sill + h),
                    (0.0, 0.0, 1.0), h, tip="Its height"))
    out.append(Grip("bottom", (mid[0], mid[1], z0 + sill), (0.0, 0.0, 1.0),
                    sill, tip="Its sill — the top stays"))
    return out


def opening_hit(o: dict, w: dict, z0: float, origin, d) -> float | None:
    """Where a camera ray (``origin``, unit ``d``) meets the HOLE of an
    opening — its rectangle on either face of the wall: the distance
    along the ray, or None (a ray along the wall's faces — the plan — never
    meets it: the plan picks by its symbol)."""
    if not straight(w):
        return None
    seg = W.centre(w)
    u = seg.u
    n = (-u[1], u[0])
    s0 = float(o["pos"]) - float(o["w"]) / 2
    s1 = float(o["pos"]) + float(o["w"]) / 2
    zs = z0 + W.opening_lift(w) + float(o.get("sill", 0.0))
    zt = zs + float(o["h"])
    dn = d[0] * n[0] + d[1] * n[1]
    if abs(dn) < 1e-6:
        return None
    best = None
    for c in (float(w["t"]) / 2, -float(w["t"]) / 2):
        px, py = seg.p0[0] + n[0] * c, seg.p0[1] + n[1] * c
        t = ((px - origin[0]) * n[0] + (py - origin[1]) * n[1]) / dn
        if t <= 0:
            continue
        hx, hy = origin[0] + d[0] * t, origin[1] + d[1] * t
        hz = origin[2] + d[2] * t
        s = (hx - seg.p0[0]) * u[0] + (hy - seg.p0[1]) * u[1]
        if s0 <= s <= s1 and zs <= hz <= zt and (best is None or t < best):
            best = t
    return best


def _col_axes(c: dict):
    a = math.radians(float(c.get("angle", 0.0)))
    return (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))


def outline_grips(loop, z: float, curves=None) -> list[Grip]:
    """Each corner of a column's / a pad's outline (free on its plane — a
    rectangle's turns it into its own outline, in one step) and each
    side's middle (the side moves parallel) — the slab's (PLANO_CONTORNO_
    JUNTAS C1, 12/11/2026). ``loop``: counter-clockwise — its CONTROL
    corners; ``curves`` on them (the shape editor): a bent side's grip on
    its arc's middle."""
    from . import curved as CV
    arcs = (curves or {}).get("arc") or {}
    out = [Grip(f"v{i}", (p[0], p[1], z), (1.0, 0.0, 0.0), 0.0, "point",
                tip="Its corner — drag it anywhere (onto the walls' faces "
                "and corners)") for i, p in enumerate(loop)]
    for i, p in enumerate(loop):
        q = loop[(i + 1) % len(loop)]
        n = _outward(list(loop), i)
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        h = CV._key(arcs, i)
        if h:                            # (+: to the left of p → q, inside)
            L = math.dist(p, q) or 1.0
            m = (m[0] - (q[1] - p[1]) / L * h, m[1] + (q[0] - p[0]) / L * h)
        out.append(Grip(f"s{i}", (m[0], m[1], z),
                        (n[0], n[1], 0.0), 0.0, "move", True,
                        "Move this side, parallel"))
    return out


def outline_changed(e: dict, key: str, v):
    """(the record with corner / side ``key`` moved by ``v``, why not or
    None) — a column's / a pad's own outline («poly»); a rectangle (a
    square pad) becomes one. Its place and angle stay."""
    from . import structure as S
    loop = [tuple(p) for p in S.outline_ctrl(e)]
    curves = S.poly_curves(e)           # (its curves stay on their corners)
    i = int(key[1:])
    if i >= len(loop):
        return None, "Gone"
    if key[0] == "v":
        loop[i] = (loop[i][0] + v[0], loop[i][1] + v[1])
    else:
        n = _outward(loop, i)
        for j in (i, (i + 1) % len(loop)):
            loop[j] = (loop[j][0] + n[0] * v, loop[j][1] + n[1] * v)
    why = S.poly_why(loop, curves)
    if why:
        return None, why
    # (its insertion point — the centre, or a corner — stays where it is:
    # the corners are measured from it; a base / a capital it had waits,
    # unbuilt, for «Back to rectangle»)
    return S.poly_record(dict(e), loop, keep_xy=True, curves=curves), None


def pad_grips(f: dict, z: float, edit: bool = True) -> list[Grip]:
    """A pad footing's grips, on its top ``z``: its middle (MOVE it, in its
    own axes) and — ``edit`` (Pro) — each corner and side (a square pad's
    corner turns it into its own outline, C1 12/11/2026)."""
    from . import structure as S
    loop = S.pad_outline(f)
    cx, cy = S.centroid(loop)
    u, v = _col_axes(f)
    out = [Grip("m", (cx, cy, z), (u[0], u[1], 0.0), 0.0, "point",
                tip="Move it — onto the columns' centres",
                extra={"e2": (v[0], v[1], 0.0), "shape": "circle"})]
    if edit:
        out += outline_grips(S.outline_ctrl(f), z, S.poly_curves(f))
    return out


def column_grips(c: dict, z: float, z0: float | None = None,
                 bot: float | None = None, edit: bool = True) -> list[Grip]:
    """A column's grips — at HALF its height (as a door's: his test,
    2026-10-12 — on its top they were lost among each other): its centre
    (a circle: MOVE it; ↑ = up / down), a grip on each face (its width /
    depth — the face opposite stays); its top (its height) and its foot
    (its base). ``z`` = its top, ``z0`` = its level's floor, ``bot`` =
    its foot. ``edit`` (Pro): its corners too — a rectangle's turn it
    into its own outline; an outline («poly») has its corners and sides
    (outline_grips) instead of the faces'."""
    from . import structure as S
    cx, cy = S.column_centre(c)
    u, v = _col_axes(c)
    w, d = float(c["w"]), float(c["d"])
    z0 = z if z0 is None else z0
    bot = z0 + float(c.get("base", 0.0)) if bot is None else bot
    zm = (z + bot) / 2 if z > bot else z
    lv = {"z0": z0, "top": z}
    # its centre: MOVE it, free on the level's plane, in its own axes (his
    # test, 2026-10-12: «it can't be dragged»); ↑ while moving: up / down
    move = Grip("m", (cx, cy, zm), (u[0], u[1], 0.0), 0.0, "point",
                tip="Move it — it lines up with the other columns · ↑ = "
                "up / down", extra=dict(lv, e2=(v[0], v[1], 0.0),
                                       shape="circle", z=True))
    ends = [Grip("top", (cx, cy, z), (0.0, 0.0, 1.0), z - z0,
                 tip="Its height — the foot stays", extra=lv),
            Grip("base", (cx, cy, bot), (0.0, 0.0, 1.0), bot - z0,
                 tip="Its foot — the top stays", extra=lv)]
    if c.get("shape") == "round":
        return [move, Grip("r", (cx + u[0] * w / 2, cy + u[1] * w / 2, zm),
                           (u[0], u[1], 0.0), w, tip="Its diameter")] + ends
    out = [move] + ends
    if S.is_poly(c):                     # its own outline: corners, sides
        return out + (outline_grips(S.outline_ctrl(c), zm,
                                    S.poly_curves(c)) if edit else [])
    if edit:                             # a rectangle's corners (→ poly)
        out += [g for g in outline_grips(S.column_outline(c, 0.0), zm)
                if g.key[0] == "v"]
    z = zm
    for key, ax, size in (("w+", u, w), ("d+", v, d)):
        for s in (1, -1):
            k = key if s == 1 else key[0] + "-"
            out.append(Grip(k, (cx + ax[0] * s * size / 2,
                                cy + ax[1] * s * size / 2, z),
                            (ax[0] * s, ax[1] * s, 0.0), size,
                            tip="Its " + ("width" if key[0] == "w"
                                          else "depth")
                            + " — the face opposite stays"))
    return out


def beam_grips(b: dict, z: float) -> list[Grip]:
    """A straight beam's: its two ends — FREE on its plane (onto another
    beam's end, a column's centre or corner, off its own line: his test,
    2026-10-12), an arrow across, and under its middle its DEPTH (its top
    stays, in the slab).

    CURVED (the shape editor, phase 2 — 17/11/2026): its ends, its arc's
    middle (how far it bends — its radius; the Pro's) and its depth; an
    INCLINED one: end B's grip at its own top (``z`` is end A's)."""
    if "a" not in b:
        return []
    from . import beamshape as BS
    from . import edition
    a, e = tuple(b["a"]), tuple(b["b"])
    L = math.dist(a, e)
    if L < 1e-6:
        return []
    u = _unit2((e[0] - a[0], e[1] - a[1]))
    n = (-u[1], u[0])
    h = float(b["h"])
    rise = BS.rise(b)
    zm = z + rise / 2
    ends = [Grip("a", (a[0], a[1], z), (1.0, 0.0, 0.0), 0.0, "point",
                 tip="Its end — drag it anywhere"),
            Grip("b", (e[0], e[1], z + rise), (1.0, 0.0, 0.0), 0.0, "point",
                 tip="Its end — drag it anywhere")]
    if b.get("m"):
        bul = BS.bulge(b)
        m = BS.centre(b).at(0.5)
        out = ends + [Grip("h", (m[0], m[1], zm - h), (0.0, 0.0, -1.0), h,
                           tip="Its depth — its top stays in the slab")]
        if not edition.lite():
            out.append(Grip("bulge", (m[0], m[1], zm), (n[0], n[1], 0.0),
                            bul, tip="Its curve — pull it deeper / flatter "
                            "(0 = straight), or type its radius",
                            extra={"chord": L}))
        return out
    m = ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)
    return ends + [
            Grip("across", (m[0], m[1], zm), (n[0], n[1], 0.0), 0.0, "move",
                 True, "Move it across — onto the columns' centres or faces"),
            Grip("h", (m[0], m[1], zm - h), (0.0, 0.0, -1.0), h,
                 tip="Its depth — its top stays in the slab")]


def _outward(pts, k):
    """The outward normal of a polygon's side k (whatever its winding)."""
    n = len(pts)
    a, b = pts[k], pts[(k + 1) % n]
    L = math.dist(a, b) or 1.0
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    s = 1.0 if area >= 0 else -1.0          # counter-clockwise: the right
    return ((b[1] - a[1]) / L * s, -(b[0] - a[0]) / L * s)


def _curved_live(e: dict) -> bool:
    from . import curved as CV
    return CV.live(e)


def slab_grips(s: dict, z: float) -> list[Grip]:
    """A drawn slab's: each corner (moves freely on its plane) and each
    side's middle (the side moves parallel to itself). With ARCS and
    ROUNDED CORNERS (curved.py, F1 13/11/2026): its clicked corners, an
    arc side's middle (how deep — its radius), a rounded corner's middle
    (its radius)."""
    from . import curved as CV
    from . import edition
    live = CV.live(s)
    pts = [tuple(p) for p in (s["ctrl"] if live else s["corners"])]
    cv = CV.clean(s.get("curves")) if live else {"r": {}, "arc": {}}
    pro = not edition.lite()       # (the Lite shows them, never edits them)
    out = []
    zc = s.get("zc") or []                    # a block's corners up / down
    if live or len(zc) != len(pts):
        zc = [0.0] * len(pts)
    for i, p in enumerate(pts):
        out.append(Grip(f"v{i}", (p[0], p[1], z + zc[i]), (1.0, 0.0, 0.0),
                        0.0, "point", tip="Its corner — drag it anywhere"))
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        h = CV._key(cv["arc"], i)
        if h and not pro:
            continue
        if h:                                 # an arc: its middle, how deep
            L = math.dist(p, q) or 1.0
            nl = (-(q[1] - p[1]) / L, (q[0] - p[0]) / L)
            m = ((p[0] + q[0]) / 2 + nl[0] * h, (p[1] + q[1]) / 2 + nl[1] * h)
            out.append(Grip(f"a{i}", (m[0], m[1], z), (nl[0], nl[1], 0.0), h,
                            tip="The arc — pull it deeper / flatter (0 = "
                                "straight), or type its radius",
                            extra={"chord": L}))
            continue
        n = _outward(pts, i)
        out.append(Grip(f"s{i}", ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, z),
                        (n[0], n[1], 0.0), 0.0, "move", True,
                        "Move this side, parallel"))
    for i, p in enumerate(pts):              # a rounded corner: its radius
        r = CV._key(cv["r"], i)
        if not r or not pro:
            continue
        prev, nxt = pts[i - 1], pts[(i + 1) % len(pts)]
        u1 = _unit2((prev[0] - p[0], prev[1] - p[1]))
        u2 = _unit2((nxt[0] - p[0], nxt[1] - p[1]))
        b = _unit2((u1[0] + u2[0], u1[1] + u2[1]))
        per = CV.radius_through(prev, p, nxt, 1.0)
        per = 1.0 / per if per > 1e-9 else 0.0
        if per <= 0:
            continue
        d = r * per
        out.append(Grip(f"r{i}", (p[0] + b[0] * d, p[1] + b[1] * d, z),
                        (b[0], b[1], 0.0), d,
                        tip="The rounded corner — drag it, or type its "
                            "radius (0 = sharp)", extra={"per": per}))
    # up / down (its «Top») over its middle, its thickness under it
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    t = float(s["t"])
    out.append(Grip("z", (cx, cy, z), (0.0, 0.0, 1.0), 0.0, "move", True,
                    "Up / down — onto the floors and the other slabs"))
    out.append(Grip("t", (cx, cy, z - t), (0.0, 0.0, -1.0), t,
                    tip="Its thickness — its top stays"))
    for j, h in enumerate(s.get("holes") or []):
        ent = CV.hole_entry(s, j)
        if ent is not None:              # an opening with arcs (F1)
            out += curved_hole_grips(j, ent, z, pro)
        else:
            out += hole_grips(j, [tuple(p) for p in h], z)
    if s.get("block") and not s.get("holes") and not live:
        # a BLOCK: an arrow up at each corner — its top there up / down
        # (his ask 21/10; 2026-10-31), a little in towards its middle
        for i, p in enumerate(pts):
            k = min(0.25, 0.25 * math.dist(p, (cx, cy)))
            L = math.dist(p, (cx, cy)) or 1.0
            q = (p[0] + (cx - p[0]) / L * k, p[1] + (cy - p[1]) / L * k)
            out.append(Grip(f"c{i}", (q[0], q[1], z + zc[i]),
                            (0.0, 0.0, 1.0), zc[i], arrow=True,
                            tip="This corner up / down — its top slopes"))
    return out


def round_hole(h) -> tuple | None:
    """(cx, cy, r) when an opening is a circle (drawn round: many points,
    all as far from the middle) — None otherwise."""
    if len(h) < 12:
        return None
    cx = sum(p[0] for p in h) / len(h)
    cy = sum(p[1] for p in h) / len(h)
    rs = [math.hypot(p[0] - cx, p[1] - cy) for p in h]
    r = sum(rs) / len(rs)
    if r < 1e-3 or max(abs(x - r) for x in rs) > 0.02 * r:
        return None
    return cx, cy, r


def hole_grips(j: int, h: list, z: float) -> list[Grip]:
    """A slab OPENING's grips (Badis's ask, 2026-10-14 — the hole round a
    stair): each corner (free on the plane), each side's middle (parallel),
    its middle (MOVE it whole); a round one: its middle and its radius."""
    if len(h) < 3:
        return []
    rnd = round_hole(h)
    if rnd:
        cx, cy, r = rnd
        return [Grip(f"h{j}m", (cx, cy, z), (1.0, 0.0, 0.0), 0.0, "point",
                     tip="Move the opening", extra={"shape": "circle"}),
                Grip(f"h{j}r", (cx + r, cy, z), (1.0, 0.0, 0.0), r,
                     tip="The opening's radius")]
    out = []
    for i, p in enumerate(h):
        out.append(Grip(f"h{j}v{i}", (p[0], p[1], z), (1.0, 0.0, 0.0), 0.0,
                        "point", tip="The opening's corner — drag it anywhere"))
    for i, p in enumerate(h):
        q = h[(i + 1) % len(h)]
        n = _outward(h, i)                  # out of the hole: into the slab
        out.append(Grip(f"h{j}s{i}", ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, z),
                        (n[0], n[1], 0.0), 0.0, "move", True,
                        "Move this side of the opening, parallel"))
    cx = sum(p[0] for p in h) / len(h)
    cy = sum(p[1] for p in h) / len(h)
    out.append(Grip(f"h{j}m", (cx, cy, z), (1.0, 0.0, 0.0), 0.0, "point",
                    tip="Move the opening", extra={"shape": "circle"}))
    return out


def curved_hole_grips(j: int, ent: dict, z: float, pro: bool) -> list[Grip]:
    """An opening drawn WITH ARCS (curved.py, F1): its clicked corners, its
    straight sides' middles, an arc's depth and a rounded corner's radius
    (Pro), its middle (move it whole)."""
    from . import curved as CV
    h = [tuple(p) for p in ent["ctrl"]]
    cv = CV.clean(ent["curves"])
    n = len(h)
    out = [Grip(f"h{j}v{i}", (p[0], p[1], z), (1.0, 0.0, 0.0), 0.0, "point",
                tip="The opening's corner — drag it anywhere")
           for i, p in enumerate(h)]
    for i, p in enumerate(h):
        q = h[(i + 1) % n]
        a = CV._key(cv["arc"], i)
        if a:
            if not pro:
                continue
            L = math.dist(p, q) or 1.0
            nl = (-(q[1] - p[1]) / L, (q[0] - p[0]) / L)
            m = ((p[0] + q[0]) / 2 + nl[0] * a, (p[1] + q[1]) / 2 + nl[1] * a)
            out.append(Grip(f"h{j}a{i}", (m[0], m[1], z), (nl[0], nl[1], 0.0),
                            a, tip="The opening's arc — deeper / flatter (0 "
                                   "= straight), or type its radius",
                            extra={"chord": L}))
            continue
        nn = _outward(h, i)
        out.append(Grip(f"h{j}s{i}", ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, z),
                        (nn[0], nn[1], 0.0), 0.0, "move", True,
                        "Move this side of the opening, parallel"))
    for i, p in enumerate(h):
        r = CV._key(cv["r"], i)
        if not r or not pro:
            continue
        prev, nxt = h[i - 1], h[(i + 1) % n]
        u1 = _unit2((prev[0] - p[0], prev[1] - p[1]))
        u2 = _unit2((nxt[0] - p[0], nxt[1] - p[1]))
        b = _unit2((u1[0] + u2[0], u1[1] + u2[1]))
        k = CV.radius_through(prev, p, nxt, 1.0)
        per = 1.0 / k if k > 1e-9 else 0.0
        if per <= 0:
            continue
        d = r * per
        out.append(Grip(f"h{j}q{i}", (p[0] + b[0] * d, p[1] + b[1] * d, z),
                        (b[0], b[1], 0.0), d,
                        tip="The opening's rounded corner — drag it, or "
                            "type its radius (0 = sharp)", extra={"per": per}))
    cx = sum(p[0] for p in h) / n
    cy = sum(p[1] for p in h) / n
    out.append(Grip(f"h{j}m", (cx, cy, z), (1.0, 0.0, 0.0), 0.0, "point",
                    tip="Move the opening", extra={"shape": "circle"}))
    return out


def curved_hole_changed(ent: dict, key: str, v):
    """(clicked corners, curves) of an opening with arcs, its grip ``key``
    (after «h<j>») at ``v`` — or (None, why)."""
    from . import curved as CV
    pts = [list(p) for p in ent["ctrl"]]
    cv = CV.clean(ent["curves"])
    if key == "m":
        return [[round(p[0] + v[0], 4), round(p[1] + v[1], 4)]
                for p in pts], cv
    i = int(key[1:])
    if i >= len(pts):
        return None, "Gone"
    if key[0] == "v":
        pts[i] = [round(pts[i][0] + v[0], 4), round(pts[i][1] + v[1], 4)]
    elif key[0] == "s":
        nn = _outward([tuple(p) for p in pts], i)
        for k in (i, (i + 1) % len(pts)):
            pts[k] = [round(pts[k][0] + nn[0] * v, 4),
                      round(pts[k][1] + nn[1] * v, 4)]
    elif key[0] == "a":
        cv["arc"].pop(str(i), None)
        L = math.dist(pts[i], pts[(i + 1) % len(pts)])
        if abs(v) > 1e-4:
            cv["arc"][str(i)] = round(max(-L, min(L, float(v))), 4)
    elif key[0] == "q":
        k = CV.radius_through(pts[i - 1], pts[i], pts[(i + 1) % len(pts)],
                              1.0)
        rad = float(v) * k if k > 1e-9 else 0.0
        cv["r"].pop(str(i), None)
        if rad > 1e-4:
            cv["r"][str(i)] = round(rad, 4)
    why = CV.why_not(pts, cv)
    if why:
        return None, why
    return pts, cv


def hole_changed(h: list, key: str, v) -> list:
    """An opening's outline with its grip ``key`` (after «h<j>») at ``v``."""
    pts = [list(p) for p in h]
    if key == "m":                                  # moved, whole
        return [[round(p[0] + v[0], 4), round(p[1] + v[1], 4)] for p in pts]
    if key == "r":                                  # its radius
        cx, cy, r = round_hole(h)
        k = float(v) / r
        return [[round(cx + (p[0] - cx) * k, 4), round(cy + (p[1] - cy) * k, 4)]
                for p in pts]
    i = int(key[1:])
    if key[0] == "v":
        pts[i] = [round(pts[i][0] + v[0], 4), round(pts[i][1] + v[1], 4)]
        return pts
    n = _outward([tuple(p) for p in h], i)
    for k in (i, (i + 1) % len(pts)):
        pts[k] = [round(pts[k][0] + n[0] * v, 4), round(pts[k][1] + n[1] * v, 4)]
    return pts


def slab_hole_hit(s: dict, top: float, origin, d):
    """Where a camera ray (``origin``, unit ``d``) goes through one of a
    slab's OPENINGS — inside its outline on the slab's top or underside:
    (distance along the ray, the opening's index), the nearest; None (his
    ask, 2026-10-26: a click in a slab's hole picked nothing — a wall's
    empty Opening picks so)."""
    from shapely.geometry import Point, Polygon
    if abs(d[2]) < 1e-9:
        return None
    best = None
    for z in (top, top - float(s.get("t", 0.2))):
        t = (z - origin[2]) / d[2]
        if t <= 0:
            continue
        pt = Point(origin[0] + d[0] * t, origin[1] + d[1] * t)
        for j, h in enumerate(s.get("holes") or []):
            if len(h) >= 3 and Polygon(h).buffer(1e-6).contains(pt) \
                    and (best is None or t < best[0]):
                best = (t, j)
    return best


def _hole_key(key: str):
    """«h3v1» → (3, "v1"); «h0m» → (0, "m")."""
    k = key[1:]
    i = 0
    while i < len(k) and k[i].isdigit():
        i += 1
    return int(k[:i]), k[i:]


def _guard_sides(pts, closed) -> list:
    n = len(pts)
    return [(i, (i + 1) % n) for i in range(n if closed and n > 2 else n - 1)]


def guard_grips(g: dict, z: float, foot=None) -> list[Grip]:
    """A low wall's / guard's (guards.py): each point (free on the plane),
    each side's middle (it moves parallel — its two points with it) and
    its height, over the middle of its first side. On its TOP — over
    ``foot(x, y)`` (``guards.support``: the slab / ground under it), else
    over ``z``."""
    pts = [tuple(p) for p in g.get("pts") or []]
    if len(pts) < 2:
        return []
    H = float(g.get("h", 1.10))

    def top(x, y):
        return (foot(x, y) if foot is not None else z) + H
    out = [Grip(f"v{i}", (p[0], p[1], top(*p)), (1.0, 0.0, 0.0), 0.0,
                "point", tip="Its point — drag it anywhere")
           for i, p in enumerate(pts)]
    closed = bool(g.get("closed"))
    for i, j in _guard_sides(pts, closed):
        a, b = pts[i], pts[j]
        u = _unit2((b[0] - a[0], b[1] - a[1]))
        if u == (0.0, 0.0):
            continue
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        out.append(Grip(f"s{i}", (m[0], m[1], top(*m)),
                        (-u[1], u[0], 0.0), 0.0, "move", True,
                        "Move this side, parallel"))
    a, b = pts[0], pts[1]
    u = _unit2((b[0] - a[0], b[1] - a[1]))
    off = 0.25                          # beside the side's own grip
    m = ((a[0] + b[0]) / 2 + u[0] * off, (a[1] + b[1]) / 2 + u[1] * off)
    out.append(Grip("h", (m[0], m[1], top(*m)), (0.0, 0.0, 1.0), H,
                    tip="Its height"))
    # its gaps: each edge slides along its line (closed up: gone)
    try:
        from . import guards as GD
    except ImportError:                  # (the Lite has no guards.py)
        return out
    for k, (s0, s1) in enumerate(GD._normal(g)):
        for key, s in ((f"ga{k}", s0), (f"gb{k}", s1)):
            (x, y), u = GD.point_at(g, s)
            out.append(Grip(key, (x, y, top(x, y) - H / 2),
                            (u[0], u[1], 0.0), 0.0, "move",
                            tip="The gap's edge — drag it shut and it is "
                                "gone"))
    return out


def glazing_grips(g: dict, z0: float) -> list[Grip]:
    """A FREE glass grid's (glazing.py): its two ends (free on the plane),
    its top (its height) and its foot (its sill — the top stays), at its
    middle. (One in an Opening has its opening's grips — ui.)"""
    a, b = tuple(g["a"]), tuple(g["b"])
    if math.dist(a, b) < 1e-6:
        return []
    base, H = float(g.get("base", 0.0)), float(g.get("h", 2.10))
    zb = z0 + base
    zm = zb + H / 2
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return [Grip("a", (a[0], a[1], zm), (1.0, 0.0, 0.0), 0.0, "point",
                 tip="Its end — drag it anywhere"),
            Grip("b", (b[0], b[1], zm), (1.0, 0.0, 0.0), 0.0, "point",
                 tip="Its end — drag it anywhere"),
            Grip("h", (m[0], m[1], zb + H), (0.0, 0.0, 1.0), H,
                 tip="Its height"),
            Grip("base", (m[0], m[1], zb), (0.0, 0.0, 1.0), base,
                 tip="Its sill — the top stays", extra={"top": base + H})]


def glazing_changed(doc: dict, e: dict, key: str, v, grip=None):
    """(the document with a free glass grid's grip at ``v``, why not)."""
    from . import structure as S
    r = dict(e)
    if key in ("a", "b"):
        r[key] = [round(e[key][0] + v[0], 4), round(e[key][1] + v[1], 4)]
    elif key == "h":
        r["h"] = round(v, 4)
    elif key == "base":
        top = float(e.get("base", 0.0)) + float(e.get("h", 2.10))
        if top - v < 0.2:
            return doc, "Too low for a grid"
        r["base"], r["h"] = round(v, 4), round(top - v, 4)
    why = S.why_not(r)
    if why:
        return doc, why
    return _struct_set(doc, r), None


def guard_changed(doc: dict, e: dict, key: str, v):
    """(the document with a guard's grip at ``v``, why not or None)."""
    from . import structure as S
    r = dict(e)
    pts = [list(p) for p in e["pts"]]
    if key[:2] in ("ga", "gb"):                # a gap's edge, along it
        from . import guards as GD
        gs = [list(x) for x in GD._normal(e)]
        k = int(key[2:])
        if k >= len(gs):
            return doc, None
        L = GD.length(e)
        s0, s1 = gs[k]
        if key[1] == "a":
            s0 = min(s0 + v, s1)
            if not e.get("closed"):
                s0 = max(s0, 0.0)
        else:
            s1 = max(s1 + v, s0)
            if not e.get("closed"):
                s1 = min(s1, L)
        if s1 - s0 > L - GD.MIN_PIECE:
            return doc, "A gap as long as the whole of it"
        gs[k] = [round(s0, 4), round(s1, 4)]
        gs = [x for x in gs if x[1] - x[0] >= GD.MIN_GAP]
        r["gaps"] = gs
        if not gs:
            r.pop("gaps")
        return _struct_set(doc, r), None
    if key == "h":
        if not 0.3 <= v <= 3.0:
            return doc, "A low wall / guard goes from 0.30 to 3.00 m high"
        r["h"] = round(v, 4)
    elif key.startswith("v"):
        i = int(key[1:])
        pts[i] = [round(pts[i][0] + v[0], 4), round(pts[i][1] + v[1], 4)]
        r["pts"] = pts
    else:
        i = int(key[1:])
        j = (i + 1) % len(pts)
        a, b = pts[i], pts[j]
        u = _unit2((b[0] - a[0], b[1] - a[1]))
        n = (-u[1], u[0])
        for k in (i, j):
            pts[k] = [round(pts[k][0] + n[0] * v, 4),
                      round(pts[k][1] + n[1] * v, 4)]
        r["pts"] = pts
    if r.get("closed") and len(pts) > 2:
        try:
            from shapely.geometry import Polygon
            if not Polygon(pts).is_valid:
                return doc, "The sides would cross"
        except Exception:  # noqa: BLE001
            pass
    why = S.why_not(r)
    if why:
        return doc, why
    return _struct_set(doc, r), None


def guard_deleted(e: dict, key: str):
    """(the guard with Delete on its grip ``key``, why not or None) — a
    side's grip: that whole side a gap; a gap's edge: the gap closed
    (his ask, 2026-10-15). None, None: not a grip Delete is for."""
    from . import guards as GD
    pts = [tuple(p[:2]) for p in e.get("pts") or []]
    if key[:2] in ("ga", "gb"):
        gs = GD._normal(e)
        k = int(key[2:])
        if k >= len(gs):
            return None, None
        return dict(e, gaps=[list(x) for i, x in enumerate(gs) if i != k]), \
            None
    if not key.startswith("s") or not key[1:].isdigit():
        return None, None
    i = int(key[1:])
    sides = dict(_guard_sides(pts, bool(e.get("closed"))))
    if i not in sides:
        return None, None
    a, b = pts[i], pts[sides[i]]
    s0 = GD.along(e, a)[0] if i else 0.0
    d = math.dist(a, b)
    if d < GD.MIN_GAP:
        return None, "That side is too short"
    r = GD.with_gap(e, s0 + d / 2, d)
    L = GD.length(e)
    if sum(s1 - s0 for s0, s1 in GD.gaps_of(r)) >= L - GD.MIN_PIECE:
        return None, "Nothing would be left — select it and Delete it all"
    return r, None


def guard_magnets(doc: dict, gid: str, key: str, z: float) -> list:
    """A guard's point: onto the walls' ends, the slabs' corners, the other
    guards' points — ("pt", …); lined up with them and its own points —
    ("x" | "y", …). Its side: onto the walls' faces and the slabs' edges
    running parallel near it — (d, anchor)."""
    st = doc.get("structure") or []
    g = next((x for x in st if x["id"] == gid), None)
    if g is None or key == "h" or key[:2] in ("ga", "gb"):
        return []
    lid = g["level"]
    pts = [tuple(p) for p in g["pts"]]
    walls = [w for w in doc.get("walls") or [] if straight(w)]
    slabs = [[tuple(p) for p in x["corners"]] for x in st
             if x.get("type") == "slab" and x["level"] == lid]
    slabs += [[tuple(p) for p in h] for x in st if x.get("type") == "slab"
              and x["level"] == lid for h in x.get("holes") or []]
    others = [tuple(p) for x in st if x.get("type") == "guard"
              and x["level"] == lid and x["id"] != gid for p in x["pts"]]
    if key.startswith("v"):
        i = int(key[1:])
        P = pts[i]
        cand = [p for o in slabs for p in o] + others + \
            [tuple(w[e]) for w in walls for e in ("a", "b")]
        out = [("pt", (Q[0] - P[0], Q[1] - P[1]), (Q[0], Q[1], z))
               for Q in cand]
        for Q in [q for n, q in enumerate(pts) if n != i] + cand:
            out.append(("x", Q[0] - P[0], (Q[0], Q[1], z)))
            out.append(("y", Q[1] - P[1], (Q[0], Q[1], z)))
        return out
    i = int(key[1:])
    a, b = pts[i], pts[(i + 1) % len(pts)]
    su = _unit2((b[0] - a[0], b[1] - a[1]))
    n = (-su[1], su[0])
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    segs = [(o[m], o[(m + 1) % len(o)]) for o in slabs for m in range(len(o))]
    for w in walls:
        cs = W.centre(w)
        wu = _unit2((w["b"][0] - w["a"][0], w["b"][1] - w["a"][1]))
        wn = (-wu[1], wu[0])
        for sg in (1.0, -1.0):
            off = sg * float(w["t"]) / 2
            segs.append(((cs.p0[0] + wn[0] * off, cs.p0[1] + wn[1] * off),
                         (cs.p1[0] + wn[0] * off, cs.p1[1] + wn[1] * off)))
    out = []
    for p, q in segs:
        ou = _unit2((q[0] - p[0], q[1] - p[1]))
        if abs(ou[0] * su[1] - ou[1] * su[0]) > 0.02:
            continue
        d = (p[0] - mid[0]) * n[0] + (p[1] - mid[1]) * n[1]
        if abs(d) <= 2.0:
            out.append((d, (mid[0] + n[0] * d, mid[1] + n[1] * d, z)))
    return out


#: Phase 2 (2026-10-13, his go): stairs, ramps, the roof's eaves
#: «Insert at» → where the click sits across the flight (ramps.axes)
_ANCHOR_K = {"left": 0.5, "right": -0.5}


def flight_grips(r: dict, ps: list, zs: float, ze: float) -> list[Grip]:
    """A ramp's / stair's: its start (MOVE it, free on its plane), its
    WIDTH (on the side away from the click — that side stays), the
    LANDING's length (L / U) and a straight ramp's LENGTH (its end).
    ``ps``: its plan pieces (ramps.pieces / stairs.layout)."""
    from . import ramps as R
    if not ps:
        return []
    (sx, sy), u, n = R.axes(r)
    w = float(r["w"])
    runs = [pc for pc in ps if pc.get("run", True)]
    a = runs[0]
    # the width's grip on its OUTER face (+ = its right): an L / U's away
    # from its turn (on the turn's side it stood between the flights —
    # his screen, 2026-10-13); a straight one's away from the click
    if r.get("shape") in ("L", "U"):
        side = 1.0 if r.get("turn") == "left" else -1.0
    else:
        side = -1.0 if r.get("anchor") == "right" else 1.0
    l1 = float(a["l"])
    zm = (float(a["z0"]) + float(a["z1"])) / 2
    out = [Grip("m", (sx, sy, zs), (u[0], u[1], 0.0), 0.0, "point",
                tip="Move it — drag it anywhere",
                extra={"e2": (n[0], n[1], 0.0), "shape": "circle"}),
           Grip("w", (sx + u[0] * l1 / 2 + n[0] * side * w / 2,
                      sy + u[1] * l1 / 2 + n[1] * side * w / 2, zm),
                (n[0] * side, n[1] * side, 0.0), w,
                tip="Its width — the other side stays",
                extra={"side": side})]
    # the OTHER outer face (his test, 2026-10-13: a U's right face had no
    # grip, so it could not go against its wall): a straight one's other
    # side; a U's second flight's outer side — its WHOLE width
    shape = r.get("shape", "straight")
    if shape not in ("L", "U"):
        out.append(Grip("w2", (sx + u[0] * l1 / 2 - n[0] * side * w / 2,
                               sy + u[1] * l1 / 2 - n[1] * side * w / 2, zm),
                        (-n[0] * side, -n[1] * side, 0.0), w,
                        tip="Its width — the other side stays",
                        extra={"side": -side}))
    elif shape == "U" and len(runs) > 1:
        b = runs[1]
        sg = -side                         # the way the turn goes (n)
        gap = float(r.get("gap", 0.0) or 0.0)
        # a U's two outer faces BOTH measure its whole width, each keeping
        # the OTHER face where it is (his test, 2026-10-13: the first
        # flight's grip grew it both ways — its width is both flights')
        g0 = out[1]
        out[1] = Grip("wl", g0.p, g0.axis, 2 * w + gap,
                      tip="Its whole width (both flights) — the other side "
                      "stays", extra={"sg": sg})
        (bx, by), (dx, dy) = b["c"], b["d"]
        lb = float(b["l"])
        out.append(Grip("wt", (bx + dx * lb / 2 + n[0] * sg * w / 2,
                               by + dy * lb / 2 + n[1] * sg * w / 2,
                               (float(b["z0"]) + float(b["z1"])) / 2),
                        (n[0] * sg, n[1] * sg, 0.0), 2 * w + gap,
                        tip="Its whole width (both flights) — the other "
                        "side stays", extra={"sg": sg}))
    land = next((pc for pc in ps if not pc.get("run", True)), None)
    if land is not None and r.get("shape") in ("L", "U"):
        (cx, cy), (dx, dy) = land["c"], land["d"]
        ll = float(land["l"])
        out.append(Grip("land", (cx + dx * ll, cy + dy * ll,
                                 float(land["z0"])), (dx, dy, 0.0),
                        float(r.get("landing", ll)),
                        tip="The landing's length"))
    if r["type"] == "ramp" and r.get("shape", "straight") == "straight":
        L = l1
        out.append(Grip("len", (sx + u[0] * L, sy + u[1] * L, ze),
                        (u[0], u[1], 0.0), L,
                        tip="Its length — the slope follows"))
    # its LANDING AT THE TOP (his idea, 2026-10-18): a grip on the front
    # face of its top — none yet: on its last step's edge — pushed out, the
    # platform grows (typed: that long; back to 0: none)
    top = R.top_piece(dict(r, top_landing=max(float(
        r.get("top_landing", 0.0) or 0.0), 0.02)), ps, zs, ze)
    if top is not None:
        (cx, cy), (dx, dy) = top["c"], top["d"]
        tl = float(r.get("top_landing", 0.0) or 0.0)
        if ze >= zs:                      # up: its far face, out along d
            p, ax = (cx + dx * top["l"], cy + dy * top["l"]), (dx, dy)
            if tl < 0.01:
                p = (cx, cy)              # (none: the last step's edge)
        else:                             # down: behind the click
            p, ax = (cx, cy), (-dx, -dy)
            if tl < 0.01:
                p = (cx + dx * top["l"], cy + dy * top["l"])
        out.append(Grip("top", (p[0], p[1], max(zs, ze)),
                        (ax[0], ax[1], 0.0), tl,
                        tip="Its landing at the top — push it out (0: none)"))
    # its LANDING AT THE BOTTOM (his ask, 2026-10-23): a grip on the face of
    # its foot — none yet: on its first step's edge, a quarter across (the
    # «move» grip has that edge's middle; a down ramp's length its end)
    foot = R.foot_piece(dict(r, foot_landing=max(float(
        r.get("foot_landing", 0.0) or 0.0), 0.02)), ps, zs, ze)
    if foot is not None:
        (cx, cy), (dx, dy) = foot["c"], foot["d"]
        fl = float(r.get("foot_landing", 0.0) or 0.0)
        if ze >= zs:                      # up: behind the click
            p, ax = (cx, cy), (-dx, -dy)
            if fl < 0.01:
                p = (cx + dx * foot["l"], cy + dy * foot["l"])
        else:                             # down: its far face, out along d
            p, ax = (cx + dx * foot["l"], cy + dy * foot["l"]), (dx, dy)
            if fl < 0.01:
                p = (cx, cy)
        if fl < 0.01:
            q = float(foot["w"]) / 4
            p = (p[0] + dy * q, p[1] - dx * q)
        out.append(Grip("foot", (p[0], p[1], min(zs, ze)),
                        (ax[0], ax[1], 0.0), fl,
                        tip="Its landing at the bottom — push it out "
                        "(0: none)"))
    return out


def _wall_faces(doc: dict, lids=None) -> list:
    """(a point, the way, length) of each face of the straight walls of
    these levels (None: of EVERY level — a line seen over another level,
    its ghost, pulls too: his test, 2026-10-13) and each side of the
    slabs' outlines (a stair's well in the slab above)."""
    out = []
    for s in doc.get("structure") or []:
        if s.get("type") != "slab" or (lids is not None
                                       and s["level"] not in lids):
            continue
        pts = [tuple(p) for p in s.get("corners") or []]
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            L = math.dist(p, q)
            if L > 1e-6:
                out.append((p, ((q[0] - p[0]) / L, (q[1] - p[1]) / L), L))
    for w in doc.get("walls") or []:
        if lids is not None and w["level"] not in lids \
                or not straight(w):
            continue
        cs = W.centre(w)
        wu = cs.u
        nn = (-wu[1], wu[0])
        t = float(w["t"])
        for f in (-1, 1):
            out.append(((cs.p0[0] + nn[0] * f * t / 2,
                         cs.p0[1] + nn[1] * f * t / 2), wu, cs.L))
    return out


def _flight_faces(doc: dict, skip: str) -> list:
    """(a point, the way, length) of each side of the OTHER stairs' /
    ramps' plan pieces, on every level — a flight lined up with the one
    under / over it (his test, 2026-10-13: only the 5 cm steps pulled)."""
    from . import model
    from . import ramps as R
    out = []
    for e in doc.get("structure") or []:
        if e.get("type") not in ("stair", "ramp") or e["id"] == skip:
            continue
        try:
            zs, ze = R.heights(e, doc, model.elevations)
            if e["type"] == "stair":
                from . import stairs as ST
                ps = ST.layout(e, zs, ze)
            else:
                ps = R.pieces(e, zs, ze, R.length_of(e, zs, ze))
        except Exception:  # noqa: BLE001 — a flight not readable: skipped
            continue
        for pc in ps:
            pts = R.piece_corners(pc)
            for i, p in enumerate(pts):
                q = pts[(i + 1) % len(pts)]
                L = math.dist(p, q)
                if L > 1e-6:
                    out.append((p, ((q[0] - p[0]) / L, (q[1] - p[1]) / L),
                                L))
    return out


def flight_magnets(doc: dict, r: dict, key: str, grip, ps: list) -> list:
    """A ramp's / stair's grips onto the WALLS' FACES (his test,
    2026-10-13: its outer face against a wall's inner face, impossible by
    5 cm steps) — of its own level and the one it reaches:
      - «w»: its outer face onto a parallel face beside its first flight
        → (width, anchor);
      - «m»: moved, each way on its own: its sides onto the faces parallel
        to it, its start onto the faces across it → ("x" | "y", d, anchor).
    ``ps``: its plan pieces."""
    from . import ramps as R
    faces = _wall_faces(doc)              # every level's walls and slabs
    faces += _flight_faces(doc, r["id"])  # …and the other stairs / ramps
    (sx, sy), u, n = R.axes(r)
    z = grip.p[2]
    out = []

    def para(wu, ax):
        return abs(wu[0] * ax[1] - wu[1] * ax[0]) <= 0.02

    def anchor(p0, wu, L, P):
        t = min(max((P[0] - p0[0]) * wu[0] + (P[1] - p0[1]) * wu[1], 0.0), L)
        return (p0[0] + wu[0] * t, p0[1] + wu[1] * t, z)
    if key in ("w", "w2", "wt", "wl"):
        a = (grip.axis[0], grip.axis[1])
        P = grip.p
        for p0, wu, L in faces:
            if not para(wu, u):
                continue
            d = (p0[0] - P[0]) * a[0] + (p0[1] - P[1]) * a[1]
            if abs(d) > 3.0:
                continue
            # beside the flight the grip is on (its middle along the wall)
            tp = (P[0] - p0[0]) * wu[0] + (P[1] - p0[1]) * wu[1]
            if not -1.0 <= tp <= L + 1.0:
                continue
            v = grip.base + d
            if v >= 0.5:
                out.append((round(v, 4), anchor(p0, wu, L, P)))
        return out
    if key in ("top", "foot"):
        # its landing at the top (bottom) onto a face ACROSS its way, ahead
        # (the façade it reaches, a slab's edge, the shaft's wall): that long
        a = (grip.axis[0], grip.axis[1])
        P = grip.p
        for p0, wu, L in faces:
            if not para(wu, (-a[1], a[0])):
                continue
            d = (p0[0] - P[0]) * a[0] + (p0[1] - P[1]) * a[1]
            if abs(d) > 6.0:
                continue
            tp = (P[0] - p0[0]) * wu[0] + (P[1] - p0[1]) * wu[1]
            if not -1.0 <= tp <= L + 1.0:
                continue
            v = grip.base + d
            if v >= 0.0:
                out.append((round(v, 4), anchor(p0, wu, L, P)))
        return out
    if key != "m":
        return out
    # its outline in its own axes (u along, n across) — every piece
    from .ramps import piece_corners
    us, ns = [], []
    for pc in ps:
        for q in piece_corners(pc):
            us.append((q[0] - sx) * u[0] + (q[1] - sy) * u[1])
            ns.append((q[0] - sx) * n[0] + (q[1] - sy) * n[1])
    if not us:
        return out
    # only the faces BESIDE it (their stretch overlapping its own, along
    # them) and near: every level's walls, any face within 3 m, made it
    # jump from one to another, its guide drawn askew to a wall far off
    # (his screen, 2026-10-13)
    u0, u1, n0, n1 = min(us), max(us), min(ns), max(ns)
    cu, cn = (u0 + u1) / 2, (n0 + n1) / 2

    def world(a_u, a_n):
        return (sx + u[0] * a_u + n[0] * a_n, sy + u[1] * a_u + n[1] * a_n)
    for p0, wu, L in faces:
        fu = (p0[0] - sx) * u[0] + (p0[1] - sy) * u[1]
        fn = (p0[0] - sx) * n[0] + (p0[1] - sy) * n[1]
        if para(wu, u):                      # a side onto it
            # the face's stretch along u, against its own
            s = wu[0] * u[0] + wu[1] * u[1]
            a0, a1 = sorted((fu, fu + s * L))
            if a1 < u0 - 0.3 or a0 > u1 + 0.3:
                continue
            # the guide square to the face, from the grip (as a column's)
            A = anchor(p0, wu, L, world(0.0, fn))
            for k in (fn - n1, fn - n0):
                if abs(k) <= 1.5:
                    out.append(("y", round(k, 4), A))
        elif para(wu, n):                    # its start / its end onto it
            s = wu[0] * n[0] + wu[1] * n[1]
            a0, a1 = sorted((fn, fn + s * L))
            if a1 < n0 - 0.3 or a0 > n1 + 0.3:
                continue
            A = anchor(p0, wu, L, world(fu, 0.0))
            for k in (fu - u0, fu - u1):
                if abs(k) <= 1.5:
                    out.append(("x", round(k, 4), A))
    return out


def roof_grips(r: dict, z: float) -> list[Grip]:
    """A roof's EAVES: a grip outside each side, at its overhang — the
    eaves' overhang (all round), a gable roof's gable ends their own. Not
    a hidden roof (behind its parapet)."""
    kind = r.get("kind")
    if kind == "hidden" or not r.get("corners"):
        return []
    if kind == "canopy":
        # a CANOPY (R4): how far out, its ends, its height — none of a
        # roof's (no eaves, no overhang)
        from . import canopy as CN
        return [Grip(k, p, ax, v, tip=tip)
                for k, p, ax, v, tip in CN.grip_points(r, z)]
    if kind == "tower":
        # a TOWER's (T, 09/12/2026 — rooftower): its eaves' overhang all
        # round, its tip up / down (steeper, flatter)
        from . import rooftower as RT
        got = RT.circle(r["corners"])
        if got is None:
            return []
        cx, cy, R = got
        o = float(r.get("overhang", 0.5))
        under, top = RT.profile(r, R)
        H = R * math.tan(math.radians(float(r.get("slope", RT.SLOPE))))
        return [Grip("e0", (cx + R + o, cy, z + under[0][1]),
                     (1.0, 0.0, 0.0), o,
                     tip="Overhang of the eaves — all round"),
                Grip("tt", (cx, cy, z + top[-1][1]), (0.0, 0.0, 1.0), H,
                     tip="Its tip: up or down — the tower steeper or "
                         "flatter")]
    pts = [tuple(p) for p in r["corners"]]
    gable = set()
    if kind == "gable" and len(pts) == 4:
        lens = [math.dist(pts[i], pts[(i + 1) % 4]) for i in range(4)]
        short = sorted(range(4), key=lambda i: lens[i])[:2]
        long_ = [i for i in range(4) if i not in short]
        # the ridge along the long sides: the gable ends are the short ones
        gable = set(short if r.get("ridge", "long") == "long" else long_)
    elif kind == "gable":                 # an L / any plan: its gable ends
        from . import structure as S
        gable = S.roof_gable_sides(r)
    elif kind == "profile" and len(pts) == 4:
        # a PROFILE roof (R3): its ends are the sides across its run
        from . import roofprofile as RPF
        _P, _c, ux, _uy, _A, _B = RPF.frame(r)
        gable = {i for i in range(4)
                 if abs(_outward(pts, i)[0] * ux[0]
                        + _outward(pts, i)[1] * ux[1]) > 0.7}
    ov = float(r.get("overhang", 0.5))
    go = float(r.get("go", ov))
    out = []
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        nn = _outward(pts, i)
        g = i in gable
        d = go if g else ov
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        # (a side AGAINST A WALL — a porch on beams leaning on the house,
        # roofbeams «ow»: no overhang there, so no grip for one)
        leans = any(math.dist(m, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
                    < 0.05 for a, b in r.get("ow") or ())
        if not leans:
            out.append(Grip(f"e{i}", (m[0] + nn[0] * d, m[1] + nn[1] * d, z),
                            (nn[0], nn[1], 0.0), d,
                            tip="Overhang of the gable ends" if g
                            else "Overhang of the eaves — all round",
                            extra={"go": g}))
        # the SIDE itself, on the walls' line: it moves parallel and the
        # overhang stays (his project, 2026-10-18: he pulled the roof's side
        # out 3 m with the eaves' grip and got a 3 m overhang all round)
        if kind == "flat" or len(pts) == 4:
            out.append(Grip(f"s{i}", (m[0], m[1], z), (nn[0], nn[1], 0.0),
                            0.0, "move", True,
                            "Move this side, parallel — the overhang stays"))
    from . import edition
    if not edition.lite() and kind in ("gable", "hip", "flat", "shed",
                                       "butterfly", "mansard"):
        from . import structure as S
        if kind == "gable" and len(pts) == 4 \
                and S.pitched_plan(r) == "rect":
            out.append(_ridge_grip(r, z))
        # its CORNERS (R3 lot 3, 06/12/2026): a gable / hip / flat one's
        # anywhere (the skeleton remade); a rectangle's two sides follow
        if kind not in S.RECT_ONLY or len(pts) == 4:
            rect = kind in S.RECT_ONLY
            for i, p in enumerate(pts):
                out.append(Grip(
                    f"v{i}", (p[0], p[1], z), (1.0, 0.0, 0.0), 0.0, "point",
                    tip="Its corner — its two sides follow: still a "
                        "rectangle" if rect else
                        "Its corner — drag it anywhere: the roof follows "
                        "its new outline"))
    if kind == "profile" and len(pts) == 4:
        # its JUNCTIONS (R3, 06/12/2026): one on each, on its end — drag it
        # across and up / down; every bay follows
        from . import roofprofile as RPF
        _P, _c, _ux, uy, _A, _B = RPF.frame(r)
        n = len(r.get("prof") or RPF.DEFAULT)
        one = int(r.get("rep", 1)) == 1
        for i, p in RPF.junction_points(r, z):
            edge = i in (0, n - 1)
            out.append(Grip(
                f"j{i}", p, (uy[0], uy[1], 0.0), 0.0, "point",
                tip=("Drag this edge: up / down — across, the roof's side "
                     "(the other junctions stay)" if one else
                     "Drag it up / down — the bays keep their width")
                if edge else
                "Drag this junction: across and up / down — every bay "
                "follows. Arrows: one way only",
                extra={"e2": (0.0, 0.0, 1.0), "shape": "circle", "j": i}))
        # each slope's middle: pulled out, an arc (R3 lot 2 — as a wall's
        # bend grip); 0: straight again
        for s, p, nrm, rise in RPF.bend_points(r, z):
            out.append(Grip(
                f"b{s}", p, nrm, rise,
                tip="Bend this slope — pull its middle: an arc (0: "
                    "straight again; a half circle at most)"))
    return out


def _ridge_grip(r: dict, z: float) -> Grip:
    """A rectangular gable's RIDGE (R3 lot 3): on its top, over the end at
    +x — across and up / down, each side's slope following."""
    from . import structure as S
    (cx, cy), ux, uy, A, B = S.gable_frame(r)
    t1, _t2, ym = S.gable_ridge(r, B)
    h1, _h2 = S.gable_eaves(r, B)
    H = h1 + (B + ym) * t1
    d1 = float(r.get("t", 0.20)) / math.cos(math.atan(t1))
    X = A + float(r.get("go", r.get("overhang", 0.5)))
    p = (cx + ux[0] * X + uy[0] * ym, cy + ux[1] * X + uy[1] * ym,
         z + H + d1)
    return Grip("r", p, (uy[0], uy[1], 0.0), 0.0, "point",
                tip="Drag the ridge: across and up / down — each side's "
                    "slope follows, the eaves stay. Arrows: one way only",
                extra={"e2": (0.0, 0.0, 1.0), "shape": "circle",
                       "ym": ym})


def flight_changed(doc: dict, e: dict, key: str, v, grip=None):
    """(the document with a ramp's / stair's grip at ``v``, why not)."""
    from . import ramps as R
    r = dict(e)
    (sx, sy), u, n = R.axes(e)
    if key == "m":                        # moved, in its own axes
        r.update(x=round(float(e["x"]) + u[0] * v[0] + n[0] * v[1], 4),
                 y=round(float(e["y"]) + u[1] * v[0] + n[1] * v[1], 4))
    elif key in ("wt", "wl"):             # a U's whole width: 2 w + gap
        w0 = float(e["w"])
        gap = float(e.get("gap", 0.0) or 0.0)
        wn = (v - gap) / 2
        if wn < (0.6 if e["type"] == "stair" else 0.5):
            return doc, "Too narrow"
        sg = (getattr(grip, "extra", None) or {}).get("sg", 1.0)
        # «wt» (the second flight's face): the first flight's outer face
        # stays; «wl» (the first's): the SECOND's outer face stays
        f = 0.5 if key == "wt" else -1.5
        mx = sx + n[0] * sg * f * (wn - w0)
        my = sy + n[1] * sg * f * (wn - w0)
        k = _ANCHOR_K.get(e.get("anchor"), 0.0) * wn
        r.update(w=round(wn, 4), x=round(mx - n[0] * k, 4),
                 y=round(my - n[1] * k, 4))
    elif key in ("w", "w2"):              # its width: the other side stays
        w0 = float(e["w"])
        if v < (0.6 if e["type"] == "stair" else 0.5):
            return doc, "Too narrow"
        side = (getattr(grip, "extra", None) or {}).get("side", 1.0)
        mx = sx + n[0] * side * (v - w0) / 2      # its first edge's middle
        my = sy + n[1] * side * (v - w0) / 2
        k = _ANCHOR_K.get(e.get("anchor"), 0.0) * v
        r.update(w=round(v, 4), x=round(mx - n[0] * k, 4),
                 y=round(my - n[1] * k, 4))
    elif key == "land":
        if v < 0.5:
            return doc, "Too short a landing"
        r["landing"] = round(v, 4)
    elif key == "len":                    # a ramp's length: the slope follows
        if v < 0.5:
            return doc, "Too short"
        r.update(L=round(v, 4), fix="length")
    elif key == "top":                    # its landing at the top
        r["top_landing"] = round(max(float(v), 0.0), 4) \
            if float(v) >= 0.05 else 0.0
    elif key == "foot":                   # …and at the bottom
        r["foot_landing"] = round(max(float(v), 0.0), 4) \
            if float(v) >= 0.05 else 0.0
    else:
        return doc, None
    why = R.why_not(r) if e["type"] == "ramp" else None
    if e["type"] == "stair":
        from . import stairs as ST
        why = ST.why_not(r)
    if why:
        return doc, why
    return _struct_set(doc, r), None


# ---- what a grip's value makes of the document ----------------------------------------
def _struct_set(doc: dict, rec: dict) -> dict:
    return dict(doc, structure=[rec if e["id"] == rec["id"] else e
                                for e in doc.get("structure") or []])


def element_changed(doc: dict, eid: str, key: str, v, grip=None):
    """(the document with a column's / beam's / slab's grip at ``v``, why
    not or None). ``grip.extra`` has the column's level floor / top."""
    from . import structure as S
    e = next((x for x in doc.get("structure") or [] if x["id"] == eid), None)
    if e is None:
        return doc, "Gone"
    r = dict(e)
    t = e["type"]
    lv = getattr(grip, "extra", None) or {}
    if t in ("stair", "ramp"):
        return flight_changed(doc, e, key, v, grip)
    if t == "guard":
        return guard_changed(doc, e, key, v)
    if t == "street":                    # streets.py (Pro)
        from .streets import grip_changed
        return grip_changed(doc, e, key, v)
    if t == "glazing":
        return glazing_changed(doc, e, key, v, grip)
    if t == "drapery":                   # interiorui.py (Pro)
        from .interiorui import grip_changed as dg
        return dg(doc, e, key, v, grip)
    if t == "fceiling":                  # a feature ceiling (ceilings.py, F2)
        from .ceilings import grip_set
        spec, why = grip_set(e.get("spec"), key, v)
        return (doc, why) if why else (_struct_set(doc, dict(e, spec=spec)),
                                       None)
    if t == "roof" and e.get("kind") == "canopy":
        # a CANOPY's grips (R4 — canopy.grip_points)
        from . import canopy as CN
        got, why = CN.grip_moved(e, key, v, doc)
        if why:
            return doc, why
        why = S.why_not(got)
        return (doc, why) if why else (_struct_set(doc, got), None)
    if t == "roof" and key == "tt":   # a TOWER's tip (rooftower)
        from . import rooftower as RT
        got = RT.circle(e["corners"])
        if got is None:
            return doc, "Gone"
        s = math.degrees(math.atan2(max(float(v), 0.0), got[2]))
        if not 5.0 <= s <= 75.0:
            return doc, "A tower's slope goes from 5° to 75°"
        r["slope"] = round(s, 2)
        return _struct_set(doc, r), None
    if t == "roof" and key.startswith("ch") and key[2:].isdigit():
        # a CHIMNEY moved over its roof (R5 lot 2 — roofchim.py)
        from . import roofchim as CH
        v = tuple(v) if isinstance(v, (tuple, list)) else (float(v), 0.0)
        cs = [dict(c) for c in e.get("chim") or []]
        i = int(key[2:])
        if i >= len(cs):
            return doc, "Gone"
        cs[i]["x"] = round(float(cs[i]["x"]) + float(v[0]), 4)
        cs[i]["y"] = round(float(cs[i]["y"]) + (float(v[1]) if len(v) > 1
                                                else 0.0), 4)
        planes = lv.get("planes")
        if planes is not None:
            rr = dict(e, chim=cs[:i] + cs[i + 1:])
            why = CH.why(rr, S._roof_faces(e, lv["base"], lv["wall_t"]),
                         planes, cs[i])
            if why:
                return doc, why
        r["chim"] = cs
        return _struct_set(doc, r), None
    if t == "roof" and key.startswith("dm") and key[2:].isdigit():
        # a DORMER moved over its roof (R5 lot 3 — roofdormer.py): its
        # front square to the eaves of the slope it lands on (``math``: the
        # module's — imported here it hid it from the whole function)
        from . import roofcut as RC
        from . import roofdormer as DM
        v = tuple(v) if isinstance(v, (tuple, list)) else (float(v), 0.0)
        ds = [dict(d) for d in e.get("dorm") or []]
        i = int(key[2:])
        if i >= len(ds):
            return doc, "Gone"
        ds[i]["x"] = round(float(ds[i]["x"]) + float(v[0]), 4)
        ds[i]["y"] = round(float(ds[i]["y"]) + (float(v[1]) if len(v) > 1
                                                else 0.0), 4)
        planes = lv.get("planes")
        if planes is not None:
            pl = RC.plane_at(planes, ds[i]["x"], ds[i]["y"])
            if pl is not None and pl.angle > 0.05:
                e1, _e2, _n = pl.axes()
                ds[i]["a"] = round(math.degrees(math.atan2(e1[1], e1[0])), 3)
            rr = dict(e, dorm=ds[:i] + ds[i + 1:])
            why = DM.why(rr, S._roof_faces(rr, lv["base"], lv["wall_t"]),
                         planes, ds[i])
            if why:
                return doc, why
        r["dorm"] = ds
        return _struct_set(doc, r), None
    if t == "roof" and key.startswith("e"):   # an eave's overhang
        if not 0.0 <= v <= 3.0:
            return doc, "An overhang goes from 0 to 3 m"
        r["go" if lv.get("go") else "overhang"] = round(v, 4)
        if not lv.get("go") and "go" not in e:
            r["go"] = float(e.get("overhang", 0.5))   # the gable ends stay
        return _struct_set(doc, r), None
    if t == "roof" and key.startswith("j") and key[1:].isdigit():
        # a PROFILE roof's junction (R3, 06/12/2026): across and up / down
        from . import roofprofile as RPF
        v = tuple(v) if isinstance(v, (tuple, list)) else (0.0, float(v))
        dy = float(v[0]) if len(v) > 0 else 0.0
        dz = (float(v[1]) if len(v) > 1 else 0.0) + \
            (float(v[2]) if len(v) > 2 else 0.0)
        got, why = RPF.junction_moved(e, int(key[1:]), dy, dz)
        if why:
            return doc, why
        why = S.why_not(got)
        return (doc, why) if why else (_struct_set(doc, got), None)
    if t == "roof" and key == "r":     # a gable's ridge (R3 lot 3)
        v = tuple(v) if isinstance(v, (tuple, list)) else (float(v), 0.0)
        dy = float(v[0]) if len(v) > 0 else 0.0
        dz = (float(v[1]) if len(v) > 1 else 0.0) + \
            (float(v[2]) if len(v) > 2 else 0.0)
        got, why = S.gable_ridge_moved(e, dy, dz)
        if why:
            return doc, why
        why = S.why_not(got)
        return (doc, why) if why else (_struct_set(doc, got), None)
    if t == "roof" and key.startswith("v") and key[1:].isdigit():
        # a roof's corner (R3 lot 3): the outline remade
        v = tuple(v) if isinstance(v, (tuple, list)) else (float(v), 0.0)
        got, why = S.roof_corner_moved(e, int(key[1:]), float(v[0]),
                                       float(v[1]) if len(v) > 1 else 0.0)
        if why:
            return doc, why
        why = S.why_not(got)
        return (doc, why) if why else (_struct_set(doc, got), None)
    if t == "roof" and key.startswith("b") and key[1:].isdigit():
        # a PROFILE roof's slope bent (R3 lot 2): its rise, metres
        from . import roofprofile as RPF
        got, why = RPF.bent_to(e, int(key[1:]), float(v))
        if why:
            return doc, why
        why = S.why_not(got)
        return (doc, why) if why else (_struct_set(doc, got), None)
    if t == "roof" and key.startswith("s"):   # a side, moved parallel
        pts = [list(p) for p in e["corners"]]
        i = int(key[1:])
        if i >= len(pts):
            return doc, "Gone"
        n = _outward([tuple(p) for p in e["corners"]], i)
        for j in (i, (i + 1) % len(pts)):
            pts[j] = [round(pts[j][0] + n[0] * v, 4),
                      round(pts[j][1] + n[1] * v, 4)]
        try:
            from shapely.geometry import Polygon
            if not Polygon(pts).is_valid or Polygon(pts).area < 0.5:
                return doc, "The sides would cross"
        except Exception:  # noqa: BLE001
            return doc, "Not a roof outline"
        r["corners"] = pts
        if e.get("kind") == "profile":
            # one bay: its junctions stay where they are, the edge's
            # stretch grows (R3 — a wall's way)
            from . import roofprofile as RPF
            r = RPF.keep_junctions(e, r)
        why = S.why_not(r)
        return (doc, why) if why else (_struct_set(doc, r), None)
    if t in ("column", "footing") and key[:1] in ("v", "s") \
            and key[1:].isdigit():
        # a corner / a side of its own outline (C1, 12/11/2026)
        got, why = outline_changed(e, key, v)
        if why:
            return doc, why
        why = S.why_not(got)
        return (doc, why) if why else (_struct_set(doc, got), None)
    if t == "footing" and key == "m":     # a pad moved, in its own axes
        u, vv = _col_axes(e)
        r.update(x=round(float(e["x"]) + u[0] * v[0] + vv[0] * v[1], 4),
                 y=round(float(e["y"]) + u[1] * v[0] + vv[1] * v[1], 4))
        return _struct_set(doc, r), None
    if t == "column":
        cx, cy = S.column_centre(e)
        u, vv = _col_axes(e)
        # its height from the floor now (a «level» height: as it stands)
        h_now = float(e["height"]) if e.get("height", "level") != "level" \
            else lv.get("top", 0.0) - lv.get("z0", 0.0)
        base = float(e.get("base", 0.0))
        if key == "m" and S.is_poly(e):   # its corners hang off x, y
            r.update(x=round(float(e["x"]) + u[0] * v[0] + vv[0] * v[1], 4),
                     y=round(float(e["y"]) + u[1] * v[0] + vv[1] * v[1], 4))
            dz = v[2] if len(v) > 2 else 0.0
            if dz:                        # up / down, whole (↑)
                r.update(base=round(base + dz, 4),
                         height=round(h_now + dz, 4))
        elif key == "m":                  # moved, in its own axes
            r.update(x=round(cx + u[0] * v[0] + vv[0] * v[1], 4),
                     y=round(cy + u[1] * v[0] + vv[1] * v[1], 4),
                     anchor="centre")
            dz = v[2] if len(v) > 2 else 0.0
            if dz:                        # up / down, whole (↑)
                r.update(base=round(base + dz, 4),
                         height=round(h_now + dz, 4))
        elif key == "top":                # its height (the foot stays)
            if v - base < 0.2:
                return doc, "Too short for a column"
            r["height"] = round(v, 4)
        elif key == "base":               # its foot (the top stays)
            if h_now - v < 0.2:
                return doc, "Too short for a column"
            r["base"] = round(v, 4)
            if e.get("height", "level") != "level":
                r["height"] = round(h_now, 4)
        elif key == "r":
            r.update(w=round(v, 4), d=round(v, 4))
        else:
            dim = "w" if key[0] == "w" else "d"
            ax = u if dim == "w" else vv
            s = 1.0 if key[1] == "+" else -1.0
            grow = (v - float(e[dim])) / 2 * s
            cx, cy = cx + ax[0] * grow, cy + ax[1] * grow
            # stored by its centre from now on: the side opposite stays
            r.update({dim: round(v, 4), "x": round(cx, 4), "y": round(cy, 4),
                      "anchor": "centre"})
    elif t == "beam" and key == "across":
        u = _unit2((e["b"][0] - e["a"][0], e["b"][1] - e["a"][1]))
        n = (-u[1], u[0])
        for k in ("a", "b", "m"):
            if e.get(k):
                r[k] = [round(e[k][0] + n[0] * v, 4),
                        round(e[k][1] + n[1] * v, 4)]
    elif t == "beam" and key == "h":
        r["h"] = round(v, 4)
    elif t == "beam" and key == "bulge":  # its curve (phase 2): 0 = straight
        from . import beamshape as BS
        r = BS.with_bulge(r, v)
    elif t == "beam":                     # an end, anywhere on its plane
        r[key] = [round(e[key][0] + v[0], 4), round(e[key][1] + v[1], 4)]
        if e.get("m"):                    # (curved: it keeps its bend)
            from . import beamshape as BS
            r = BS.with_bulge(r, BS.bulge(e))
    elif t == "slab" and key == "z":      # up / down (its «Top»)
        r["offset"] = round(float(e.get("offset", 0.0)) + v, 4)
        # (a block's base / a ceiling's height go with it: its top follows
        # them — 0.15.0)
        if e.get("block"):
            r["base"] = round(float(e.get("base", 0.0)) + v, 4)
        elif e.get("ceiling"):
            r["ch"] = round(float(e.get("ch", 2.60)) + v, 4)
    elif t == "slab" and key == "t":      # its thickness
        if v < 0.02:
            return doc, "Too thin for a slab"
        r["t"] = round(v, 4)
        # (its top stays — a block's base / a ceiling's height move under
        # it, 0.15.0)
        top = float(e.get("offset", 0.0))
        if e.get("block"):
            r["base"] = round(top - v, 4)
        elif e.get("ceiling"):
            r["ch"] = round(top - v, 4)
    elif t == "slab" and key.startswith("c"):   # a block's corner up / down
        i = int(key[1:])
        zc = list(e.get("zc") or [0.0] * len(e["corners"]))
        if i >= len(zc):
            return doc, "Gone"
        if float(e["t"]) + v < 0.02:
            return doc, "Too low — under its foot"
        zc[i] = round(v, 4)
        r["zc"] = zc if any(abs(x) > 1e-6 for x in zc) else None
        if r["zc"] is None:
            r.pop("zc")
    elif t == "slab" and key.startswith("h"):   # one of its openings
        j, k = _hole_key(key)
        holes = [list(h) for h in e.get("holes") or []]
        from . import curved as CV
        ent = CV.hole_entry(e, j)
        if ent is not None:              # an opening with arcs (F1)
            pts, cv = curved_hole_changed(ent, k, v)
            if pts is None:
                return doc, cv
            r = CV.with_hole(r, j, pts, cv)
            try:
                from shapely.geometry import Polygon
                if not Polygon(r["holes"][j]).is_valid:
                    return doc, "The sides would cross"
            except Exception:  # noqa: BLE001
                return doc, "Not an opening"
            why = S.holes_fit(r, e)
            if why:
                return doc, why
            return _struct_set(doc, r), None
        if j >= len(holes) or (k == "r" and not round_hole(holes[j])):
            return doc, "Gone"
        if k == "r" and float(v) < 0.05:
            return doc, "Too small for an opening"
        holes[j] = hole_changed(holes[j], k, v)
        r["holes"] = holes
    elif t == "slab" and key[:1] in ("a", "r") or (
            t == "slab" and key[:1] in ("v", "s") and _curved_live(e)):
        # a slab with ARCS / ROUNDED CORNERS (curved.py, F1 13/11/2026):
        # its clicked corners moved, an arc deepened, a radius changed —
        # the fine outline made again from them
        from . import curved as CV
        if not CV.live(e):
            return doc, "Gone"
        pts = [list(p) for p in e["ctrl"]]
        cv = CV.clean(e["curves"])
        i = int(key[1:])
        if i >= len(pts):
            return doc, "Gone"
        if key[0] == "v":
            pts[i] = [round(pts[i][0] + v[0], 4), round(pts[i][1] + v[1], 4)]
        elif key[0] == "s":
            n = _outward([tuple(p) for p in pts], i)
            for j in (i, (i + 1) % len(pts)):
                pts[j] = [round(pts[j][0] + n[0] * v, 4),
                          round(pts[j][1] + n[1] * v, 4)]
        elif key[0] == "a":
            cv["arc"].pop(str(i), None)
            L = math.dist(pts[i], pts[(i + 1) % len(pts)])
            if abs(v) > 1e-4:
                cv["arc"][str(i)] = round(max(-L, min(L, float(v))), 4)
        else:
            prev, p, nxt = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            per = CV.radius_through(prev, p, nxt, 1.0)
            rad = float(v) * per if per > 1e-9 else 0.0
            cv["r"].pop(str(i), None)
            if rad > 1e-4:
                cv["r"][str(i)] = round(rad, 4)
        why = CV.why_not(pts, cv)
        if why:
            return doc, why
        try:
            from shapely.geometry import Polygon
            if not Polygon(CV.expand(pts, cv)).is_valid:
                return doc, "The sides would cross"
        except Exception:  # noqa: BLE001
            return doc, "Not a slab outline"
        r = CV.with_curves(r, pts, cv)
    elif t == "slab":
        pts = [list(p) for p in e["corners"]]
        if key.startswith("v"):
            i = int(key[1:])
            pts[i] = [round(pts[i][0] + v[0], 4), round(pts[i][1] + v[1], 4)]
        else:
            i = int(key[1:])
            n = _outward([tuple(p) for p in e["corners"]], i)
            for j in (i, (i + 1) % len(pts)):
                pts[j] = [round(pts[j][0] + n[0] * v, 4),
                          round(pts[j][1] + n[1] * v, 4)]
        try:
            from shapely.geometry import Polygon
            if not Polygon(pts).is_valid:
                return doc, "The sides would cross"
        except Exception:  # noqa: BLE001
            return doc, "Not a slab outline"
        r["corners"] = pts
    if t == "slab":                 # its openings stay inside it, apart
        why = S.holes_fit(r, e)
        if why:
            return doc, why
    why = S.why_not(r)
    if why:
        return doc, why
    return _struct_set(doc, r), None


def _half_along(c: dict, d) -> float:
    """Half a column's size along the plan way ``d``."""
    if c.get("shape") == "round":
        return float(c["w"]) / 2
    cu, cv = _col_axes(c)
    return (abs(cu[0] * d[0] + cu[1] * d[1]) * float(c["w"])
            + abs(cv[0] * d[0] + cv[1] * d[1]) * float(c["d"])) / 2


def beam_magnets(doc: dict, bid: str, key: str, z: float = 0.0) -> list:
    """(value, anchor) — a beam's END onto the columns its line runs
    through (their centre, their faces) and onto the other beams (as a
    wall's end); moved ACROSS: its axis onto the columns' centres, or its
    side flush with their faces (a guide from that column)."""
    from . import structure as S
    st = doc.get("structure") or []
    e = next((x for x in st if x["id"] == bid), None)
    if e is None or e.get("m"):
        return []
    cols = [c for c in st if c.get("type") == "column"
            and c["level"] == e["level"]]
    a, b = tuple(e["a"]), tuple(e["b"])
    if key == "across":
        u = _unit2((b[0] - a[0], b[1] - a[1]))
        n = (-u[1], u[0])
        L, hw = math.dist(a, b), float(e["w"]) / 2
        out = []
        for c in cols:
            cx, cy = S.column_centre(c)
            along = (cx - a[0]) * u[0] + (cy - a[1]) * u[1]
            if not -0.5 <= along <= L + 0.5:
                continue                  # not along it
            q = (cx - a[0]) * n[0] + (cy - a[1]) * n[1]
            h = _half_along(c, n)
            A = (cx, cy, z)
            out.append((q, A))                       # its axis on the centre
            out.append((q + h - hw, A))              # flush with a face
            out.append((q - h + hw, A))
        return [(round(v, 4), A) for v, A in out if abs(v) <= 3.0]
    beams = [S.as_wall(x, shrink=0.0) for x in st
             if x.get("type") == "beam" and x["level"] == e["level"]
             and not x.get("m")]
    fake = {"walls": [dict(bb, level=e["level"]) for bb in beams]}
    out = [(m, None) for m in end_magnets(fake, bid, key)]
    other = "a" if key == "b" else "b"
    O = tuple(e[other])
    u = _unit2((e[key][0] - O[0], e[key][1] - O[1]))
    for c in cols:
        cx, cy = S.column_centre(c)
        along = (cx - O[0]) * u[0] + (cy - O[1]) * u[1]
        off = abs((cx - O[0]) * u[1] - (cy - O[1]) * u[0])
        h = _half_along(c, u)
        if along <= 0 or off > max(h, _half_along(c, (-u[1], u[0]))):
            continue                     # its line doesn't pass the column
        A = (cx, cy, z)
        out.append((along, A))            # its centre
        out.append((along - h, A))        # its near / far face
        out.append((along + h, A))
    return [(round(v, 4), A) for v, A in out if v > 0.1]


NEAR_COL = 8.0          # m: columns whose top / foot a column lines up with
NEAR_BEAM = 6.0         # m: beams whose underside it lines up with


def _nearest_on(a, b, p):
    """The point of segment a–b nearest to p (plan)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, (
        (p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return (a[0] + dx * t, a[1] + dy * t)


def _col_span(doc: dict, c: dict, info: dict):
    """(foot, top) of a column as built — ``info`` = levels_info."""
    li = info.get(c["level"])
    if li is None:
        return None
    top = li["under"] if c.get("height", "level") == "level" \
        else li["z0"] + float(c["height"])
    return li["z0"] + float(c.get("base", 0.0)), top


def vertical_magnets(doc: dict, kind: str, eid: str, key: str,
                     info: dict, p) -> list:
    """(value, anchor) for the grips that go UP / DOWN (his test,
    2026-10-12: «the problem is the vertical»):

    - a column's top / foot: the tops and feet of the columns near it,
      the floors, the slabs' undersides, the beams' undersides of its
      level — value = that height over its floor;
    - a beam's depth: the other beams' of its level;
    - a slab up / down: the floors, the other slabs' tops of its level —
      value = how far; its thickness: the other slabs'."""
    from . import structure as S
    st = doc.get("structure") or []
    e = next((x for x in st if x["id"] == eid), None)
    if e is None or e["level"] not in info:
        return []
    z0 = info[e["level"]]["z0"]
    out = []
    floors = [(li["z0"], None) for li in info.values()] + \
        [(li["under"], None) for li in info.values()]
    if kind == "column" and key in ("top", "base"):
        for o in st:
            if o["id"] == eid or o["level"] not in info:
                continue
            # only what stands NEAR it, the guide to its nearest point —
            # one to a beam's middle far off ran across the view (his
            # screen, 2026-10-12)
            if o.get("type") == "column":
                ox, oy = S.column_centre(o)
                if math.dist((ox, oy), p[:2]) > NEAR_COL:
                    continue
                sp = _col_span(doc, o, info)
                if sp:
                    out += [(zz, (ox, oy, zz)) for zz in sp]
            elif o.get("type") == "beam" and o["level"] == e["level"]:
                q = _nearest_on(o["a"], o["b"], p[:2])
                if math.dist(q, p[:2]) > NEAR_BEAM:
                    continue
                zb = info[o["level"]]["z0"] + info[o["level"]]["height"] \
                    - float(o["h"])
                out.append((zb, (q[0], q[1], zb)))
        out += floors
        return [(round(zz - z0, 4), A) for zz, A in out]
    if kind == "beam" and key == "h":
        for o in st:
            if o.get("type") == "beam" and o["id"] != eid \
                    and o["level"] == e["level"]:
                m = _nearest_on(o["a"], o["b"], p[:2])
                if math.dist(m, p[:2]) > NEAR_BEAM * 2:
                    continue
                zb = info[o["level"]]["z0"] + info[o["level"]]["height"] \
                    - float(o["h"])
                out.append((float(o["h"]), (m[0], m[1], zb)))
        return [(round(v, 4), A) for v, A in out]
    if kind == "slab":
        top = z0 + float(e.get("offset", 0.0))
        for o in st:
            if o.get("type") != "slab" or o["id"] == eid \
                    or o["level"] != e["level"]:
                continue
            cx = sum(q[0] for q in o["corners"]) / len(o["corners"])
            cy = sum(q[1] for q in o["corners"]) / len(o["corners"])
            ot = z0 + float(o.get("offset", 0.0))
            if key == "z":
                out.append((ot - top, (cx, cy, ot)))
            elif key == "t":
                out.append((float(o["t"]), (cx, cy, ot - float(o["t"]))))
        if key == "z":
            out += [(zz - top, A) for zz, A in floors]
        return [(round(v, 4), A) for v, A in out]
    return []


def wall_top_magnets(doc: dict, wid: str, key: str, info: dict, p,
                     wall_h, guides=()) -> list:
    """(value, anchor) for a wall's top arrows (h0 / h1 / hp): the heights
    of the walls near it at their ends (its own other end, its ridge), the
    floors and the slabs' undersides, the beams' undersides of its level
    near it, and the host's GUIDES — a guide point near it, a level guide
    line passing it (his ask, 2026-10-30). ``wall_h(wall)``: a flat
    wall's height; ``guides``: the host's (``point`` + ``direction``)."""
    walls = doc.get("walls") or []
    w = next((x for x in walls if x["id"] == wid), None)
    if w is None or w["level"] not in info:
        return []
    z0 = info[w["level"]]["z0"]
    out = [(li["z0"], None) for li in info.values()] + \
        [(li["under"], None) for li in info.values()]
    for x in walls:
        if x["level"] != w["level"] or not straight(x) or x.get("cw"):
            continue
        L = math.dist(x["a"], x["b"])
        for end, s in (("a", 0.0), ("b", L)):
            if x["id"] == wid and end == ("a" if key == "h0" else "b"):
                continue                  # the end being dragged
            P = x[end]
            if math.dist(P, p[:2]) > NEAR_COL:
                continue
            h = W.top_h(x, s) if W.top_of(x) is not None else wall_h(x)
            out.append((z0 + h, (P[0], P[1], z0 + h)))
        top = W.top_of(x)
        if top is not None and top["kind"] == "gable" and \
                not (x["id"] == wid and key == "hp"):
            u = _unit2((x["b"][0] - x["a"][0], x["b"][1] - x["a"][1]))
            q = (x["a"][0] + u[0] * top["at"] * L,
                 x["a"][1] + u[1] * top["at"] * L)
            if math.dist(q, p[:2]) <= NEAR_COL:
                out.append((z0 + top["hp"], (q[0], q[1], z0 + top["hp"])))
    for o in doc.get("structure") or []:
        if o.get("type") == "beam" and o["level"] == w["level"] \
                and "a" in o:
            q = _nearest_on(o["a"], o["b"], p[:2])
            if math.dist(q, p[:2]) <= NEAR_BEAM:
                zb = z0 + info[o["level"]]["height"] - float(o["h"])
                out.append((zb, (q[0], q[1], zb)))
    for g in guides or ():
        try:
            P = g.point
            P = (float(P.x()), float(P.y()), float(P.z())) \
                if hasattr(P, "x") else tuple(P)
            d = g.direction
            if d is None:                 # a guide point near it
                if math.dist(P[:2], p[:2]) <= NEAR_COL:
                    out.append((P[2], P))
                continue
            d = (float(d.x()), float(d.y()), float(d.z())) \
                if hasattr(d, "x") else tuple(d)
            if abs(d[2]) > 1e-6:
                continue                  # not level: no one height
            dd = math.hypot(d[0], d[1])
            if dd < 1e-9:
                continue
            # its distance in plan from the arrow (an infinite line)
            off = abs((p[0] - P[0]) * d[1] - (p[1] - P[1]) * d[0]) / dd
            if off <= 1.0:
                t = ((p[0] - P[0]) * d[0] + (p[1] - P[1]) * d[1]) / dd ** 2
                q = (P[0] + d[0] * t, P[1] + d[1] * t, P[2])
                out.append((P[2], q))
        except Exception:  # noqa: BLE001 — a guide of another shape
            continue
    return [(round(zz - z0, 4), A) for zz, A in out if zz - z0 > 0.1]


def beam_end_magnets(doc: dict, bid: str, key: str, z: float) -> list:
    """A beam's END, free on its plane: onto a point — another beam's end,
    a column's centre or corner («pt»); else lined up, each way (X / Y),
    with those points (a guide each)."""
    from . import structure as S
    st = doc.get("structure") or []
    e = next((x for x in st if x["id"] == bid), None)
    if e is None:
        return []
    P = tuple(e[key])
    pts = []
    for o in st:
        if o["level"] != e["level"]:
            continue
        if o.get("type") == "beam" and o["id"] != bid and not o.get("m"):
            pts += [tuple(o["a"]), tuple(o["b"])]
        elif o.get("type") == "column":
            pts.append(S.column_centre(o))
            if o.get("shape") != "round":
                pts += [tuple(q) for q in S.column_outline(o, 0.0)]
    # its own other end: square with it
    other = tuple(e["b" if key == "a" else "a"])
    out = [("pt", (Q[0] - P[0], Q[1] - P[1]), (Q[0], Q[1], z)) for Q in pts]
    for Q in pts + [other]:
        out.append(("x", Q[0] - P[0], (Q[0], Q[1], z)))
        out.append(("y", Q[1] - P[1], (Q[0], Q[1], z)))
    return out


def _column_move_magnets(doc: dict, c: dict, z: float) -> list:
    """A column MOVED, in its own axes (u = its width's way, v = its
    depth's): each way on its own — its centre in line with another
    column's centre, its face in line with that column's face (a row
    lined up by its faces), or flush with a wall's face beside it.
    ("x" | "y", value, anchor)."""
    from . import structure as S
    u, v = _col_axes(c)
    cx, cy = S.column_centre(c)
    out = []
    for way, ax in (("x", u), ("y", v)):
        mine = _half_along(c, ax)
        for o in doc.get("structure") or []:
            if o.get("type") != "column" or o["id"] == c["id"] \
                    or o["level"] != c["level"]:
                continue
            ox, oy = S.column_centre(o)
            q = (ox - cx) * ax[0] + (oy - cy) * ax[1]
            if abs(q) > 60.0:
                continue
            h = _half_along(o, ax)
            A = (ox, oy, z)
            out.append((way, q, A))                   # centre on its centre
            if abs(h - mine) > 1e-4:                  # faces on its faces
                out.append((way, q + h - mine, A))
                out.append((way, q - h + mine, A))
        for w in doc.get("walls") or []:          # of every level
            if not straight(w):
                continue
            wu = _unit2((w["b"][0] - w["a"][0], w["b"][1] - w["a"][1]))
            if abs(wu[0] * ax[0] + wu[1] * ax[1]) > 0.02:
                continue                              # not across this way
            cs = W.centre(w)
            t_on = (cx - cs.p0[0]) * wu[0] + (cy - cs.p0[1]) * wu[1]
            if not -0.5 <= t_on <= cs.L + 0.5:
                continue                              # not beside it
            n = (-wu[1], wu[0])
            tt = min(max(t_on, 0.0), cs.L)
            for f in (-1, 1):
                p0 = (cs.p0[0] + n[0] * f * float(w["t"]) / 2,
                      cs.p0[1] + n[1] * f * float(w["t"]) / 2)
                q = (p0[0] - cx) * ax[0] + (p0[1] - cy) * ax[1]
                A = (p0[0] + wu[0] * tt, p0[1] + wu[1] * tt, z)
                for k in (q - mine, q + mine):        # its face on that face
                    if abs(k) <= 3.0:
                        out.append((way, k, A))
    return [(w_, round(k, 4), A) for w_, k, A in out]


OUTLINE_NEAR = 3.0      # m: the walls' faces / corners a corner looks at


def outline_magnets(doc: dict, e: dict, key: str, z: float) -> list:
    """A column's / a pad's outline (C1, 12/11/2026). A CORNER: onto the
    walls' corners as built, the points where their FACES cross (an
    angled wall's exact corner — Stephan #106), the drawn ends, the other
    columns' corners — ("pt", (dx, dy), anchor); along a wall's face or
    another column's side at any angle — ("ln", (px, py, ux, uy), anchor);
    lined up with its own other corners — ("x" | "y", d, anchor). A SIDE:
    onto the faces and sides parallel to it — (d, anchor)."""
    from . import structure as S
    st = doc.get("structure") or []
    lid = e["level"]
    loop = [tuple(p) for p in S.outline_ctrl(e)]
    i = int(key[1:])
    if i >= len(loop):
        return []
    walls = [w for w in doc.get("walls") or [] if w.get("level") == lid
             and W.why_not(w) is None]
    segs, corners = [], []
    try:
        for pcs in W.plan(walls).values():
            for pc in pcs:
                for lp in [pc["outer"]] + list(pc.get("holes") or []):
                    lp = [tuple(p[:2]) for p in lp]
                    corners += lp
                    segs += list(zip(lp, lp[1:] + lp[:1]))
    except Exception:  # noqa: BLE001 — without the walls' plan: the rest
        pass
    others = [S.column_outline(c, 0.0) for c in st
              if c.get("type") == "column" and c.get("level") == lid
              and c["id"] != e["id"] and S.why_not(c) is None]
    for lp in others:
        lp = [tuple(p) for p in lp]
        segs += list(zip(lp, lp[1:] + lp[:1]))

    def seg_near(a, b, P):
        q = _nearest_on(a, b, P)
        return math.dist(q, P), q
    if key[0] == "v":
        P = loop[i]
        near = [(a, b) for a, b in segs if math.dist(a, b) > 1e-6
                and seg_near(a, b, P)[0] <= OUTLINE_NEAR]
        pts = [q for q in corners if math.dist(q, P) <= OUTLINE_NEAR]
        pts += [tuple(w[k]) for w in walls for k in ("a", "b")
                if k in w and math.dist(w[k], P) <= OUTLINE_NEAR]
        pts += [tuple(q) for lp in others for q in lp
                if math.dist(q, P) <= OUTLINE_NEAR]
        for j, (a, b) in enumerate(near):         # the faces crossing
            for c2, d2 in near[j + 1:]:
                got = W._meet(("line", a, _unit2((b[0] - a[0], b[1] - a[1]))),
                              ("line", c2, _unit2((d2[0] - c2[0],
                                                   d2[1] - c2[1]))))
                if got and math.dist(got[0], P) <= OUTLINE_NEAR / 2:
                    pts.append(tuple(got[0]))
        out = [("pt", (Q[0] - P[0], Q[1] - P[1]), (Q[0], Q[1], z))
               for Q in pts]
        for a, b in near:
            u = _unit2((b[0] - a[0], b[1] - a[1]))
            _d, q = seg_near(a, b, P)
            out.append(("ln", (a[0] - P[0], a[1] - P[1], u[0], u[1]),
                        (q[0], q[1], z)))
        for j, Q in enumerate(loop):              # its own other corners
            if j != i:
                out.append(("x", Q[0] - P[0], (Q[0], Q[1], z)))
                out.append(("y", Q[1] - P[1], (Q[0], Q[1], z)))
        return out
    a, b = loop[i], loop[(i + 1) % len(loop)]
    n = _outward(loop, i)
    su = _unit2((b[0] - a[0], b[1] - a[1]))
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    L = math.dist(a, b)
    out = []
    for p, q in segs:
        if math.dist(p, q) < 1e-6:
            continue
        ou = _unit2((q[0] - p[0], q[1] - p[1]))
        if abs(ou[0] * su[1] - ou[1] * su[0]) > 0.02:
            continue                              # not parallel to the side
        t0 = (p[0] - mid[0]) * su[0] + (p[1] - mid[1]) * su[1]
        t1 = (q[0] - mid[0]) * su[0] + (q[1] - mid[1]) * su[1]
        if max(t0, t1) < -L / 2 - 0.5 or min(t0, t1) > L / 2 + 0.5:
            continue                              # not beside it
        dd = (p[0] - mid[0]) * n[0] + (p[1] - mid[1]) * n[1]
        if abs(dd) <= 2.0:
            tt = min(max((t0 + t1) / 2, -L / 2), L / 2)
            out.append((dd, (mid[0] + n[0] * dd + su[0] * tt,
                             mid[1] + n[1] * dd + su[1] * tt, z)))
    return [(round(v, 6), A) for v, A in out]


def pad_magnets(doc: dict, fid: str, key: str, z: float) -> list:
    """A pad's: moved — its middle onto the centres of its level's columns
    (in its own ways, as its move grip); its corners / sides — as a
    column's outline (outline_magnets)."""
    from . import structure as S
    st = doc.get("structure") or []
    f = next((x for x in st if x["id"] == fid), None)
    if f is None:
        return []
    if key != "m":
        return outline_magnets(doc, f, key, z)
    cx, cy = S.centroid(S.pad_outline(f))
    u, v = _col_axes(f)
    out = []
    for c in st:
        if c.get("type") != "column" or c.get("level") != f["level"]:
            continue
        q = S.column_centre(c)
        dx, dy = q[0] - cx, q[1] - cy
        if math.hypot(dx, dy) > 30.0:
            continue
        out.append(("pt", (dx * u[0] + dy * u[1], dx * v[0] + dy * v[1]),
                    (q[0], q[1], z)))
    return out


def column_magnets(doc: dict, cid: str, key: str, z: float) -> list:
    """A column's face lined up with the faces of the columns in its row
    (the same line across the face) and onto the walls' faces near it."""
    from . import structure as S
    st = doc.get("structure") or []
    c = next((x for x in st if x["id"] == cid), None)
    if c is None or key == "r":
        return []
    if key[:1] in ("v", "s") and key[1:].isdigit():   # its outline (C1)
        return outline_magnets(doc, c, key, z)
    if key == "m":
        return _column_move_magnets(doc, c, z)
    u, vv = _col_axes(c)
    dim = "w" if key[0] == "w" else "d"
    s = 1.0 if key[1] == "+" else -1.0
    D = ((u if dim == "w" else vv)[0] * s, (u if dim == "w" else vv)[1] * s)
    cx, cy = S.column_centre(c)
    size = float(c[dim])
    # the face opposite stays: the size is measured from it, along D
    F = (cx - D[0] * size / 2, cy - D[1] * size / 2)
    out = []
    for o in st:                  # the faces of the columns in its row
        if o.get("type") != "column" or o["id"] == cid \
                or o["level"] != c["level"] or o.get("shape") == "round":
            continue
        ou, ov = _col_axes(o)
        if min(abs(ou[0] * D[1] - ou[1] * D[0]),
               abs(ou[0] * D[0] + ou[1] * D[1])) > 0.02:
            continue                      # turned another way
        ox, oy = S.column_centre(o)
        co = (ox - F[0]) * D[0] + (oy - F[1]) * D[1]
        half = (float(o["w"]) if abs(ou[0] * D[0] + ou[1] * D[1]) > 0.5
                else float(o["d"])) / 2
        for q in (co - half, co + half):
            if abs(q - size) <= 1.5:      # near: the row it stands in
                out.append((q, (ox + D[0] * (q - co), oy + D[1] * (q - co),
                                z)))
        # the SAME SIZE as a column near it (its size that way): the guide
        # runs from that column's face (his test, 2026-10-12: a row of
        # equal columns gave nothing to line up with while resizing)
        if math.dist((ox, oy), (cx, cy)) <= NEAR_COL and \
                abs(2 * half - size) > 1e-4:
            out.append((2 * half, (ox + D[0] * half, oy + D[1] * half, z)))
    for b in st:                  # flush with the side of a beam beside it
        if b.get("type") != "beam" or b["level"] != c["level"] \
                or b.get("m"):
            continue
        bu = _unit2((b["b"][0] - b["a"][0], b["b"][1] - b["a"][1]))
        if abs(bu[0] * D[0] + bu[1] * D[1]) > 0.02:
            continue                      # not along the face
        q0 = _nearest_on(b["a"], b["b"], (cx, cy))
        if math.dist(q0, (cx, cy)) > 1.5 + float(b["w"]):
            continue
        for s2 in (-1, 1):
            side = (q0[0] + D[0] * s2 * float(b["w"]) / 2,
                    q0[1] + D[1] * s2 * float(b["w"]) / 2)
            q = (side[0] - F[0]) * D[0] + (side[1] - F[1]) * D[1]
            if abs(q - size) <= 1.5:
                out.append((q, (side[0], side[1], z)))
    for w in doc.get("walls") or []:  # the faces of the walls along it
        if w["level"] != c["level"] or not straight(w):
            continue
        wu = _unit2((w["b"][0] - w["a"][0], w["b"][1] - w["a"][1]))
        if abs(wu[0] * D[0] + wu[1] * D[1]) > 0.02:
            continue                      # not parallel to the face
        cs = W.centre(w)
        t_on = (F[0] - cs.p0[0]) * wu[0] + (F[1] - cs.p0[1]) * wu[1]
        if not -0.5 <= t_on <= cs.L + 0.5:
            continue                      # not beside it
        n = (-wu[1], wu[0])
        for f in (-1, 1):                 # its two faces
            p0 = (cs.p0[0] + n[0] * f * float(w["t"]) / 2,
                  cs.p0[1] + n[1] * f * float(w["t"]) / 2)
            q = (p0[0] - F[0]) * D[0] + (p0[1] - F[1]) * D[1]
            if abs(q - size) <= 1.5:
                tt = min(max(t_on, 0.0), cs.L)
                out.append((q, (p0[0] + wu[0] * tt, p0[1] + wu[1] * tt, z)))
    return [(round(v, 4), A) for v, A in out if v >= 0.05]


def _flight_outlines(doc: dict, lid) -> list:
    """The outlines the ramps / stairs open in level ``lid``'s slab."""
    try:
        from . import model
        from . import structure as S
        return [[tuple(p) for p in c] for c in
                S.flight_cuts(doc, model.elevations).get(lid, [])]
    except Exception:  # noqa: BLE001 — nothing to stick to
        return []


def hole_magnets(doc: dict, s: dict, key: str, z: float, walls: list) -> list:
    """A slab OPENING's corner: onto the corners of the stairs' / ramps'
    openings, the walls' ends, the columns' corners, the slab's and the
    other openings' corners — ("pt", …); lined up with them, each way —
    ("x" | "y", …). Its side: onto the parallel sides of those outlines
    and the walls' faces near it — (d, anchor). Moved whole: nothing."""
    from . import structure as S
    from . import curved as CV
    j, k = _hole_key(key)
    holes = [[tuple(p) for p in h] for h in s.get("holes") or []]
    if j >= len(holes) or k in ("m", "r") or k[:1] in ("a", "q"):
        return []
    h = holes[j]
    ent = CV.hole_entry(s, j)            # with arcs: its clicked corners
    if ent is not None:
        h = [tuple(p) for p in ent["ctrl"]]
    lid = s["level"]
    st = doc.get("structure") or []
    outlines = _flight_outlines(doc, lid) + [pts for i, pts in
                                             enumerate(holes) if i != j]
    outlines.append([tuple(p) for p in s["corners"]])
    cols = [S.column_outline(c, 0.0) for c in st if c.get("type") == "column"
            and c["level"] == lid and c.get("shape") != "round"]
    if k[0] == "v":
        i = int(k[1:])
        P = h[i]
        others = [p for o in outlines + cols for p in o]
        others += [tuple(w[e]) for w in walls for e in ("a", "b")]
        out = [("pt", (Q[0] - P[0], Q[1] - P[1]), (Q[0], Q[1], z))
               for Q in others]
        for Q in [q for n, q in enumerate(h) if n != i] + others:
            out.append(("x", Q[0] - P[0], (Q[0], Q[1], z)))
            out.append(("y", Q[1] - P[1], (Q[0], Q[1], z)))
        return out
    i = int(k[1:])
    a, b = h[i], h[(i + 1) % len(h)]
    n = _outward(h, i)
    su = _unit2((b[0] - a[0], b[1] - a[1]))
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    segs = [(o[m], o[(m + 1) % len(o)]) for o in outlines + cols
            for m in range(len(o))]
    for w in walls:                       # a wall's two faces
        cs = W.centre(w)
        wu = _unit2((w["b"][0] - w["a"][0], w["b"][1] - w["a"][1]))
        wn = (-wu[1], wu[0])
        for sg in (1.0, -1.0):
            off = sg * float(w["t"]) / 2
            segs.append(((cs.p0[0] + wn[0] * off, cs.p0[1] + wn[1] * off),
                         (cs.p1[0] + wn[0] * off, cs.p1[1] + wn[1] * off)))
    out = []
    for p, q in segs:
        ou = _unit2((q[0] - p[0], q[1] - p[1]))
        if abs(ou[0] * su[1] - ou[1] * su[0]) > 0.02:
            continue                          # not parallel
        d = (p[0] - mid[0]) * n[0] + (p[1] - mid[1]) * n[1]
        if abs(d) <= 2.0:
            t0 = (p[0] - mid[0]) * su[0] + (p[1] - mid[1]) * su[1]
            t1 = (q[0] - mid[0]) * su[0] + (q[1] - mid[1]) * su[1]
            tt = min(max((t0 + t1) / 2, -1.0), 1.0)
            out.append((d, (mid[0] + n[0] * d + su[0] * tt,
                            mid[1] + n[1] * d + su[1] * tt, z)))
    return out


def slab_magnets(doc: dict, sid: str, key: str, z: float) -> list:
    """A slab's corner: onto the points of its level (another slab's
    corner, a wall's end, a column's corner) — ("pt", (dx, dy), anchor);
    lined up, each way, with the other corners of its own outline and the
    walls' ends — ("x" | "y", d, anchor). A slab's side: onto the line and
    faces of the walls running parallel to it, near — (d, anchor)."""
    from . import structure as S
    st = doc.get("structure") or []
    s = next((x for x in st if x["id"] == sid), None)
    if s is None:
        return []
    lid = s["level"]
    if key[:1] in ("a", "r"):            # an arc's depth, a corner's radius
        return []
    from . import curved as CV           # (with curves: its clicked corners)
    pts = [tuple(p) for p in CV.control(s)]
    # the walls of EVERY level (a line seen over another level pulls too —
    # his test, 2026-10-13)
    walls = [w for w in doc.get("walls") or [] if straight(w)]
    if key.startswith("h"):
        return hole_magnets(doc, s, key, z, walls)
    if key.startswith("v"):
        i = int(key[1:])
        P = pts[i]
        others = [tuple(p) for x in st if x.get("type") == "slab"
                  and x["level"] == lid and x["id"] != sid
                  for p in x["corners"]]
        others += [tuple(w[e]) for w in walls for e in ("a", "b")]
        others += [tuple(q) for c in st if c.get("type") == "column"
                   and c["level"] == lid and c.get("shape") != "round"
                   for q in S.column_outline(c, 0.0)]
        out = [("pt", (Q[0] - P[0], Q[1] - P[1]), (Q[0], Q[1], z))
               for Q in others]
        lines = [Q for j, Q in enumerate(pts) if j != i] + \
            [tuple(w[e]) for w in walls for e in ("a", "b")]
        for Q in lines:
            out.append(("x", Q[0] - P[0], (Q[0], Q[1], z)))
            out.append(("y", Q[1] - P[1], (Q[0], Q[1], z)))
        return out
    i = int(key[1:])
    a, b = pts[i], pts[(i + 1) % len(pts)]
    n = _outward(pts, i)
    su = _unit2((b[0] - a[0], b[1] - a[1]))
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    L = math.dist(a, b)
    out = []
    for w in walls:
        wu = _unit2((w["b"][0] - w["a"][0], w["b"][1] - w["a"][1]))
        if abs(wu[0] * su[1] - wu[1] * su[0]) > 0.02:
            continue                          # not parallel to the side
        cs = W.centre(w)
        wn = (-wu[1], wu[0])
        # beside it: their stretches overlap along the side
        t0 = (w["a"][0] - mid[0]) * su[0] + (w["a"][1] - mid[1]) * su[1]
        t1 = (w["b"][0] - mid[0]) * su[0] + (w["b"][1] - mid[1]) * su[1]
        if max(t0, t1) < -L / 2 or min(t0, t1) > L / 2:
            continue
        for p0 in (tuple(w["a"]),
                   (cs.p0[0] + wn[0] * float(w["t"]) / 2,
                    cs.p0[1] + wn[1] * float(w["t"]) / 2),
                   (cs.p0[0] - wn[0] * float(w["t"]) / 2,
                    cs.p0[1] - wn[1] * float(w["t"]) / 2)):
            q = (p0[0] - mid[0]) * n[0] + (p0[1] - mid[1]) * n[1]
            if abs(q) <= 2.0:
                tt = min(max((t0 + t1) / 2, -L / 2), L / 2)
                out.append((q, (mid[0] + n[0] * q + su[0] * tt,
                                mid[1] + n[1] * q + su[1] * tt, z)))
    # the sides of the OTHER slabs of its level, parallel and beside it —
    # two slabs meet without a gap (his test, 2026-10-12)
    for x in st:
        if x.get("type") != "slab" or x["id"] == sid or x["level"] != lid:
            continue
        op = [tuple(p) for p in x["corners"]]
        for j in range(len(op)):
            p, q2 = op[j], op[(j + 1) % len(op)]
            ou = _unit2((q2[0] - p[0], q2[1] - p[1]))
            if abs(ou[0] * su[1] - ou[1] * su[0]) > 0.02:
                continue
            t0 = (p[0] - mid[0]) * su[0] + (p[1] - mid[1]) * su[1]
            t1 = (q2[0] - mid[0]) * su[0] + (q2[1] - mid[1]) * su[1]
            if max(t0, t1) < -L / 2 or min(t0, t1) > L / 2:
                continue                      # not beside it
            d = (p[0] - mid[0]) * n[0] + (p[1] - mid[1]) * n[1]
            if abs(d) <= 3.0:
                tt = min(max((t0 + t1) / 2, -L / 2), L / 2)
                out.append((d, (mid[0] + n[0] * d + su[0] * tt,
                                mid[1] + n[1] * d + su[1] * tt, z)))
    return [(round(v, 4), A) for v, A in out]


def opening_changed(doc: dict, oid: str, key: str, v: float,
                    wall_height: float):
    """(the document with the opening's grip ``key`` at value ``v``, why
    not or None)."""
    from . import structure as S
    ops = doc.get("openings") or []
    o = next((x for x in ops if x["id"] == oid), None)
    w = next((x for x in doc["walls"] if o and x["id"] == o["wall"]), None)
    if o is None or w is None:
        return doc, "Gone"
    pos, ow = float(o["pos"]), float(o["w"])
    sill, h = float(o.get("sill", 0.0)), float(o["h"])
    if o.get("corner") in ("a", "b") and key in ("left", "right", "w2"):
        # a corner window's width on either wall, to the corner's outside
        from . import cornerwin as CW
        info = CW.ends_info(doc, w).get(o["corner"]) or {}
        if not info.get("other"):
            return doc, "Not joined to another wall there"
        if v < 0.3:
            return doc, "Too small for an opening"
        w_out = ow + info["eh"]
        w2_out = float(o.get("w2", ow)) + info["eo"]
        n = CW.stored(o, w, o["corner"], info,
                      w_out if key == "w2" else v,
                      v if key == "w2" else w2_out)
        why = S.opening_room(n, w, ops, wall_height)
        if why:
            return doc, why
        return dict(doc, openings=[n if x["id"] == oid else x
                                   for x in ops]), None
    n = dict(o)
    if key == "left":
        n.update(w=v, pos=pos + ow / 2 - v / 2)
    elif key == "right":
        n.update(w=v, pos=pos - ow / 2 + v / 2)
    elif key == "top":
        n.update(h=v)
    elif key == "bottom":
        n.update(sill=v, h=sill + h - v)
        if v < 0:
            return doc, "Not under the floor"
    elif key == "pos":
        n.update(pos=pos + v)
    for k in ("w", "h", "sill", "pos"):
        if k in n:
            n[k] = round(float(n[k]), 4)
    why = S.opening_room(n, w, ops, wall_height)
    if why:
        return doc, why
    if key in ("left", "right", "pos") and w.get("kind", "line") == "line" \
            and not o.get("corner"):
        # 5 cm off a corner's face (0.15.0, S.opening_span) — an edge
        # already nearer may only move away from it
        lo, hi = S.opening_span(doc, w, pos)
        e0, e1 = n["pos"] - n["w"] / 2, n["pos"] + n["w"] / 2
        if (e0 < lo - 1e-6 and e0 < pos - ow / 2 - 1e-6) or \
                (e1 > hi + 1e-6 and e1 > pos + ow / 2 + 1e-6):
            return doc, "Too close to the corner"
    return dict(doc, openings=[n if x["id"] == oid else x for x in ops]), None


def _with_top(w: dict, key: str, v: float, flat_h: float):
    """(wall with its top's ``key`` at v, why not or None) — h0 / h1: an
    end's height (a flat wall becomes SLOPED: his OK, 2026-10-30); hp: a
    gable's ridge; at: where the ridge is, v along it (m)."""
    top = W.top_of(w)
    if top is None:
        if key not in ("h0", "h1"):
            return w, "Gone"
        top = {"kind": "slope", "h0": flat_h, "h1": flat_h,
               "was": w.get("height", "level")}
    top = dict(top)
    L = W.drawn(w).L
    if key == "at":
        if not 0.05 * L - 1e-6 <= v <= 0.95 * L + 1e-6:
            return w, "Its ridge stays inside the wall"
        top["at"] = v / L
    else:
        if v - max(float(w.get("base", 0.0)), 0.0) < 0.10:
            return w, "Too low for a wall"
        if v > W.TOP_H[1]:
            return w, "Too high"
        top[key] = v
        if top["kind"] == "gable" and key != "hp" and v > top["hp"]:
            return w, "Over its ridge — raise the ridge first"
        if key == "hp" and v < max(top["h0"], top["h1"]):
            return w, "Under its ends"
    top = W.clean_top(top, top.get("was", "level"))
    return dict(w, top=top, height=W.top_peak(top)), None


def joined_end(doc: dict, w: dict, end: str) -> list:
    """[(wall id, its end)] of the straight walls of its level whose end
    is at this wall's ``end`` (a corner)."""
    P = tuple(w[end])
    return [(x["id"], e) for x in doc.get("walls") or []
            if x["id"] != w["id"] and x["level"] == w["level"]
            and straight(x) and not x.get("cw")
            for e in ("a", "b") if math.dist(x[e], P) <= TOL]


def reshaped(walls: list) -> tuple:
    """(walls, why not or None): each wall with a SHAPE (F2) whose length
    changed takes its shape along (wallshape.stretched, the anchor rule) —
    or the change is refused: «Its shape doesn't fit that length»."""
    from . import wallshape as WS
    out = []
    for x in walls:
        prof = WS.profile_of(x)
        if prof is not None:
            got = WS.stretched(prof, W.drawn(x).L)
            if got is None:
                return walls, f"«{x.get('name', 'Wall')}»: {WS.WHY_LENGTH}"
            if got is not prof:
                x = dict(x, profile=got)
        out.append(x)
    return out, None


def wall_changed(doc: dict, wid: str, key: str, v: float,
                 flat_h=None, carry: bool = False):
    """(the document with the wall's grip ``key`` at value ``v``, why not
    or None). An END: the wall's new length; the corner's walls follow —
    one in line with it keeps its line (it gets shorter / longer), one at
    an angle TURNS on its other end, as «Edit walls ▸ Move points» does
    (his call, 2026-11-19: «the end of a line twists it; its middle pulls
    it straight» — moving it across was what its own arrow does: two
    grips, one effect). ACROSS: moved by v (wallmove). Its TOP
    (h0 / h1 / hp / at): ``flat_h(wall)`` = a flat wall's height now;
    ``carry`` (Shift when taken): the joined walls' end at that corner
    goes up / down with it."""
    from . import wallmove
    walls = doc.get("walls") or []
    w = next((x for x in walls if x["id"] == wid), None)
    if w is not None and key == "bend":   # bent into an arc / straight again
        why = bend_why(w, doc.get("openings") or ())
        if why:
            return doc, why
        new_w = with_bend(w, v)
        if new_w == w:
            return doc, None
        why = W.why_not(new_w)
        if why:
            return doc, why
        return dict(doc, walls=[new_w if x["id"] == wid else x
                                for x in walls]), None
    if w is None or not straight(w):
        return doc, "Gone"
    if key in ("h0", "h1", "hp", "at") and w.get("profile"):
        from .wallshape import profile_of
        if profile_of(w) is not None:
            return doc, "Its shape is edited in its window's Shape tab"
    if key in ("h0", "h1", "hp", "at"):
        fh = flat_h or (lambda x: float(x["height"])
                        if x.get("height", "level") != "level" else 3.0)
        new_w, why = _with_top(w, key, v, fh(w))
        if why:
            return doc, why
        repl = {wid: new_w}
        if carry and key in ("h0", "h1"):
            for xid, e in joined_end(doc, w, "a" if key == "h0" else "b"):
                x = next(y for y in walls if y["id"] == xid)
                x2, why = _with_top(x, "h0" if e == "a" else "h1", v, fh(x))
                if why:
                    return doc, f"«{x.get('name', 'Wall')}»: {why}"
                repl[xid] = x2
        return dict(doc, walls=[repl.get(x["id"], x) for x in walls]), None
    if key == "across":
        if abs(v) < 1e-9:
            return doc, None
        new, notes = wallmove.move(doc, {wid: wallmove.across(w, v)})
        return new, _short(notes)
    if v < max(float(w.get("t", 0.1)), 0.10):
        return doc, "Too short"
    other = "a" if key == "b" else "b"
    E, O = tuple(w[key]), tuple(w[other])
    uk = _unit2((E[0] - O[0], E[1] - O[1]))
    En = (round(O[0] + uk[0] * v, 4), round(O[1] + uk[1] * v, 4))
    d = (En[0] - E[0], En[1] - E[1])
    if math.hypot(*d) < 1e-6:
        return doc, None
    # every straight wall ending at that corner: its end goes there too —
    # one in line gets shorter / longer, one at an angle turns on its
    # other end (which stays, and so do the walls joined there)
    ends = {(wid, key)}
    for x in walls:
        if x["id"] == wid or x["level"] != w["level"] or not straight(x):
            continue
        for end in ("a", "b"):
            if math.dist(x[end], E) <= TOL:
                ends.add((x["id"], end))
    out, slid = [], {}
    for x in walls:
        hit = [e for i, e in ends if i == x["id"]]
        if hit:
            x = dict(x)
            for e in hit:
                if e == "a" and list(x["a"]) != list(En):
                    # its start moved: the openings keep their distance
                    # from its end that stays (in line: their place)
                    slid[x["id"]] = math.dist(x["a"], x["b"]) - \
                        math.dist(En, x["b"])
                x[e] = [En[0], En[1]]
            if math.dist(x["a"], x["b"]) < max(float(x.get("t", 0.1)), 0.10):
                return doc, f"«{x.get('name', 'Wall')}» would get too short"
            why = W.why_not(x)
            if why:
                return doc, why
        out.append(x)
    out, why = reshaped(out)
    if why:
        return doc, why
    new = dict(doc, walls=out)
    if slid:     # their start moved: openings keep their place on the wall
        new["openings"] = [dict(o, pos=round(float(o["pos"]) - slid[o["wall"]],
                                             4)) if o["wall"] in slid else o
                           for o in new.get("openings") or []]
    return new, None


def end_magnets(doc: dict, wid: str, key: str) -> list[float]:
    """The lengths at which a wall's END (``key``) lands exactly on another
    wall of its level — its drawn line, either face, or one of its ends
    lying on this wall's line — so a grip let go there JOINS (his test,
    2026-10-12: a 5 cm step stopped it 1–2 cm off, and it stayed loose)."""
    walls = doc.get("walls") or []
    w = next((x for x in walls if x["id"] == wid), None)
    if w is None or not straight(w):
        return []
    other = "a" if key == "b" else "b"
    O = tuple(w[other])
    u = _unit2((w[key][0] - O[0], w[key][1] - O[1]))
    out = []
    for x in walls:
        if x["id"] == wid or x["level"] != w["level"] or not straight(x):
            continue
        a, b = tuple(x["a"]), tuple(x["b"])
        for P in (a, b):                 # its end on my line: meet it
            v = (P[0] - O[0], P[1] - O[1])
            along = v[0] * u[0] + v[1] * u[1]
            if along > 0 and abs(v[0] * u[1] - v[1] * u[0]) <= TOL:
                out.append(along)
        ux = _unit2((b[0] - a[0], b[1] - a[1]))
        den = u[0] * ux[1] - u[1] * ux[0]
        if abs(den) < 0.05:              # parallel: no crossing
            continue
        n = (-ux[1], ux[0])
        c = W.centre(x)
        Lx = math.dist(a, b)
        for off in (0.0, None, -1, 1):   # its line drawn, centre, faces
            if off is None:
                p0 = c.p0
            elif off == 0.0:
                p0 = a
            else:
                p0 = (c.p0[0] + n[0] * off * float(x["t"]) / 2,
                      c.p0[1] + n[1] * off * float(x["t"]) / 2)
            # O + u s = p0 + ux r
            dx, dy = p0[0] - O[0], p0[1] - O[1]
            s = (dx * ux[1] - dy * ux[0]) / den
            r = (dx * u[1] - dy * u[0]) / den
            if s > 0 and -float(x["t"]) <= r <= Lx + float(x["t"]):
                out.append(s)
    return sorted({round(s, 4) for s in out})


def opening_magnets(doc: dict, z0s: dict, oid: str, key: str) -> list:
    """[(value, anchor)] — where a door's / window's grip lines up with
    the OTHER openings (his ask, 2026-10-12: «without temporary alignment
    guides it is almost impossible»); ``anchor`` = the world point it
    lines up with (the dashed guide is drawn from it).

    - a side or the centre: with the sides and centres of the openings in
      PARALLEL walls — on every level (a façade lined up floor over floor);
    - the top / the sill: with the tops and sills of its level's openings
      (the windows' heads with the doors').
    ``z0s`` = {level id: its floor's height}."""
    ops = doc.get("openings") or []
    walls = {w["id"]: w for w in doc.get("walls") or []}
    o = next((x for x in ops if x["id"] == oid), None)
    w = walls.get(o["wall"]) if o else None
    if w is None or not straight(w) or w["level"] not in z0s:
        return []
    seg = W.centre(w)
    u = seg.u
    pos, ow = float(o["pos"]), float(o["w"])
    sill, h = float(o.get("sill", 0.0)), float(o["h"])
    z0 = z0s[w["level"]] + W.opening_lift(w)     # raised walls: their floor
    out = []
    for p in ops:
        pw = walls.get(p["wall"])
        if p["id"] == oid or pw is None or not straight(pw) \
                or pw["level"] not in z0s:
            continue
        ps = W.centre(pw)
        pu = ps.u
        pz0 = z0s[pw["level"]] + W.opening_lift(pw)
        pp, pwd = float(p["pos"]), float(p["w"])
        psill, ph = float(p.get("sill", 0.0)), float(p["h"])

        def world(s, z, ps=ps, pu=pu):
            return (ps.p0[0] + pu[0] * s, ps.p0[1] + pu[1] * s, z)
        # only in the SAME PLANE: its wall, the walls on its line, the
        # floors above / below (his test, 2026-10-12: parallel walls across
        # a room gave guides at odd angles — too many, no use)
        if abs(u[0] * pu[1] - u[1] * pu[0]) > 0.02:
            continue                           # not parallel
        across = abs((ps.p0[0] - seg.p0[0]) * -u[1]
                     + (ps.p0[1] - seg.p0[1]) * u[0])
        if across > max(float(w["t"]), float(pw["t"])) / 2 + PLANE_TOL:
            continue                           # another plane
        if key in ("left", "right", "pos"):
            if pw["level"] == w["level"]:
                continue                       # its own floor: they'd overlap
            zm = pz0 + psill + ph / 2
            for s2 in (pp - pwd / 2, pp, pp + pwd / 2):
                A = world(s2, zm)
                q = (A[0] - seg.p0[0]) * u[0] + (A[1] - seg.p0[1]) * u[1]
                if key == "left":
                    out.append((pos + ow / 2 - q, A))
                elif key == "right":
                    out.append((q - pos + ow / 2, A))
                else:                          # its centre or a side on it
                    for mine in (0.0, -ow / 2, ow / 2):
                        out.append((q - pos - mine, A, mine))
        elif key in ("top", "bottom") and pw["level"] == w["level"]:
            for z in (pz0 + psill + ph, pz0 + psill):
                if z == pz0 + psill and p["kind"] == "door":
                    continue                   # a door's foot: the floor
                A = world(pp, z)
                out.append(((z - z0 - sill) if key == "top" else (z - z0), A))
    # (value, the point lined up with, how far along the grip's axis from
    # the grip ITS lined-up point is — a side, when the centre is dragged)
    # one per value (a façade repeats the same line floor after floor):
    # the nearest point lined up with — its guide is the shortest
    me = (seg.p0[0] + u[0] * pos, seg.p0[1] + u[1] * pos, z0 + sill + h / 2)
    best: dict = {}
    for m in out:
        v = round(m[0], 4)
        d = math.dist(me, m[1])
        if v not in best or d < best[v][0]:
            best[v] = (d, (v, m[1], m[2] if len(m) > 2 else 0.0))
    out = [b[1] for b in best.values()]
    if key == "pos":
        return out
    return [m for m in out if m[0] >= 0.2 or (key == "bottom"
                                              and m[0] >= 0.0)]


def _short(notes) -> str | None:
    for n in notes or ():
        if n.startswith("not stretched"):
            return "A joined wall would get too short"
    return None


def fits(doc: dict, wall_ids, wall_height) -> str | None:
    """Every opening of these walls still in its wall (a wall shortened)."""
    from . import structure as S
    walls = {w["id"]: w for w in doc["walls"]}
    ops = doc.get("openings") or []
    for o in ops:
        if o["wall"] in wall_ids and o["wall"] in walls:
            why = S.opening_room(o, walls[o["wall"]], ops,
                                 wall_height(walls[o["wall"]]))
            if why:
                return f"«{o.get('name', 'Opening')}»: {why}"
    return None


# ---- the mouse on a grip's axis -----------------------------------------------------------
def axis_param(to_px, p, axis, mouse, h: float = 0.5):
    """How far along ``axis`` from ``p`` (m) the screen point ``mouse``
    lies — None when the axis is seen end-on (or behind the eye).
    ``to_px(x, y, z)`` → (px, py) | None."""
    q = [to_px(p[0] + axis[0] * t, p[1] + axis[1] * t, p[2] + axis[2] * t)
         for t in (-h, 0.0, h)]
    if any(x is None for x in q):
        return None
    dx, dy = q[2][0] - q[0][0], q[2][1] - q[0][1]
    span = math.hypot(dx, dy)
    if span < MIN_PX_PER_M * 2 * h:
        return None
    ex, ey = dx / span, dy / span

    def s(pt):
        return (pt[0] - q[1][0]) * ex + (pt[1] - q[1][1]) * ey
    sm, s1, sp = s(q[0]), 0.0, s(q[2])
    # s(t) = (α t + β) / (γ t + 1), t in units of h; β = s(0) = 0
    if abs(sp - sm) < 1e-9:
        return None
    g = (2 * s1 - sp - sm) / (sp - sm)
    a = sp * (g + 1) - s1
    sv = s(mouse)
    den = a - sv * g
    if abs(den) < 1e-9:
        return None
    return (sv - s1) / den * h


def _solve(A, b):
    """Gaussian elimination (small systems) — None when singular."""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[piv][c]) < 1e-12:
            return None
        M[c], M[piv] = M[piv], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def _quad_area(px) -> float:
    """The area of the image of a unit square (points 00, 10, 01, 11)."""
    return abs(sum(px[i][0] * px[j][1] - px[j][0] * px[i][1]
                   for i, j in ((0, 1), (1, 3), (3, 2), (2, 0)))) / 2


def plane_param(to_px, p, e1, e2, mouse, h: float = 1.0):
    """(s, t) of the screen point ``mouse`` on the plane through ``p``
    spanned by ``e1`` / ``e2`` (m) — a homography solved from four points
    (exact in perspective). None when the plane is seen edge-on."""
    st = [(0.0, 0.0), (h, 0.0), (0.0, h), (h, h)]
    px = [to_px(p[0] + e1[0] * s + e2[0] * t, p[1] + e1[1] * s + e2[1] * t,
                p[2] + e1[2] * s + e2[2] * t) for s, t in st]
    if any(q is None for q in px):
        return None
    if _quad_area(px) < 1e-6:            # edge-on: a line
        return None
    A, b = [], []
    for (s, t), (x, y) in zip(st, px):
        A.append([s, t, 1, 0, 0, 0, -s * x, -t * x])
        b.append(x)
        A.append([0, 0, 0, s, t, 1, -s * y, -t * y])
        b.append(y)
    H = _solve(A, b)
    if H is None:
        return None
    a_, b_, c_, d_, e_, f_, g_, h_ = H
    X, Y = mouse
    sol = _solve([[a_ - g_ * X, b_ - h_ * X], [d_ - g_ * Y, e_ - h_ * Y]],
                 [X - c_, Y - f_])
    return None if sol is None else (sol[0], sol[1])


E2 = (0.0, 1.0, 0.0)    # a point grip's second way (its plane: level)

END_ON = 0.2           # an axis this short next to the others there: end-on


def _span(to_px, p, d) -> float:
    a = to_px(p[0] - d[0] * 0.5, p[1] - d[1] * 0.5, p[2] - d[2] * 0.5)
    b = to_px(p[0] + d[0] * 0.5, p[1] + d[1] * 0.5, p[2] + d[2] * 0.5)
    return math.dist(a, b) if a and b else 0.0


def seen(to_px, g: Grip) -> bool:
    """The grip shows and its axis is not seen end-on — measured against
    the world's axes AT that point (the far end of a long wall in
    perspective is small, not end-on: his model, 2026-10-12)."""
    if to_px(*g.p) is None:
        return False
    if g.mode == "point":                 # free on its plane: not edge-on
        e2 = g.extra.get("e2", E2)
        q = [to_px(g.p[0] + g.axis[0] * s + e2[0] * t,
                   g.p[1] + g.axis[1] * s + e2[1] * t,
                   g.p[2] + g.axis[2] * s + e2[2] * t)
             for s, t in ((0, 0), (1, 0), (0, 1), (1, 1))]
        if any(x is None for x in q):
            return False
        most = max(_span(to_px, g.p, d) for d in
                   ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
        return most > 0 and _quad_area(q) >= (END_ON * most) ** 2
    mine = _span(to_px, g.p, g.axis)
    most = max(_span(to_px, g.p, d) for d in
               ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    return mine >= 1.5 and mine >= END_ON * most and \
        axis_param(to_px, g.p, g.axis, to_px(*g.p)) is not None


def snapped(g: Grip, delta: float, fine: bool) -> float:
    """The grip's value for a move of ``delta`` along its axis: a size to
    the step (5 cm, Shift 1 cm), a move by steps."""
    step = FINE if fine else STEP
    if g.mode == "move":
        return round(round(delta / step) * step, 4)
    return round(round((g.base + delta) / step) * step, 4)


def _nearest(magnets: list, p, point: bool) -> list:
    """One magnet per value, its anchor the NEAREST to the grip: a row of
    columns lines up the same value 40 m away too — the guide went to one
    off the screen and was never seen (his test, 2026-10-12)."""
    best: dict = {}
    for m in magnets:
        if point:
            key, A = (m[0], round(m[1], 4) if m[0] not in ("pt", "ln") else
                      tuple(round(c, 4) for c in m[1])), m[2]
        else:
            key, A = round(m[0], 4), m[1]
        # one with a point to show wins over one without (a floor's height
        # equal to the neighbour column's top hid its guide: his screen,
        # 2026-10-12)
        d = math.dist(p, A) if A is not None else float("inf")
        if key not in best or d < best[key][0]:
            best[key] = (d, m)
    return [b[1] for b in best.values()]


# ---- the mouse over the 3D view ---------------------------------------------------------
class GripControl(QObject):
    """The viewport's event filter (installed last: it sees a press
    first). It takes only a press ON a grip; the rest goes to the host.

    ``owner`` gives: ``grip_targets()`` → (kind, id, [Grip]) | None,
    ``grip_value(kind, id, grip, v)`` → (doc, why), ``grip_live(doc)``,
    ``grip_store(doc, kind, id, note)``, ``grip_back()``, ``viewport``."""

    def __init__(self, owner) -> None:
        super().__init__()
        self.owner = owner
        self.hot = None              # the grip key under the mouse
        self.drag = None             # dict while a grip moves
        self.eat_release = False
        self._typed = ""
        self._v = None               # another view the mouse is in / drawn on

    # -- helpers ------------------------------------------------------------------------
    def _on(self):
        """The view at work: the main one, unless the host shows several
        and the mouse (or the drawing) is on another."""
        v = self._v
        if v is None:
            return self.owner.viewport
        try:
            import shiboken6
            if shiboken6.isValid(v) and v.scene is self.owner.viewport.scene:
                return v
        except Exception:  # noqa: BLE001 — not a view any more: the main one
            pass
        self._v = None
        return self.owner.viewport

    def _refresh(self) -> None:
        """Every view showing the grips is drawn again."""
        each = getattr(self.owner, "each_view", None)
        for v in (each() if each else (self.owner.viewport,)):
            v.update()

    def _px(self, x, y, z):
        from . import compat
        return compat.to_pixel(self._on(), x, y, z)

    def _targets(self):
        try:
            return self.owner.grip_targets()
        except Exception:  # noqa: BLE001 — never in the host's way
            return None

    def _grip_at(self, x, y):
        t = self._targets()
        if not t:
            return None, None
        best = None
        for g in t[2]:
            if not seen(self._px, g):
                continue
            q = self._px(*g.p)
            if g.arrow:
                # the whole arrow takes it, shaft and heads — a square near
                # it still wins (+3 px)
                e = self._arrow_way(g, q[0], q[1])
                if e is None:
                    continue
                reach = ARROW_ARM + ARROW_HEAD
                f = min(max((x - q[0]) * e[0] + (y - q[1]) * e[1], -reach),
                        reach)
                d = math.dist((q[0] + e[0] * f, q[1] + e[1] * f), (x, y)) + 3
                if d - 3 > ARROW_HIT:
                    continue
            else:
                d = math.dist(q, (x, y))
                if d > HIT_PX:
                    continue
            if best is None or d < best[0]:
                best = (d, g)
        return t, (best[1] if best else None)

    def _arrow_way(self, g, x, y):
        """The arrow's way on the screen (a unit 2-D vector), or None."""
        q = self._px(g.p[0] + g.axis[0] * 0.1, g.p[1] + g.axis[1] * 0.1,
                     g.p[2] + g.axis[2] * 0.1)
        if not q:
            return None
        dx, dy = q[0] - x, q[1] - y
        L = math.hypot(dx, dy)
        if L < 1e-6:
            return None
        return dx / L, dy / L

    # -- the drag ---------------------------------------------------------------------
    def _start(self, t, g, x, y) -> None:
        point = g.mode == "point"
        if point:
            t0 = plane_param(self._px, g.p, g.axis, g.extra.get("e2", E2),
                             (x, y)) or (0.0, 0.0)
        else:
            t0 = axis_param(self._px, g.p, g.axis, (x, y)) or 0.0
        try:
            raw = self.owner.grip_magnets(t[0], t[1], g)
            # a point's: ("pt" | "x" | "y", value, anchor) as they come
            # (value, anchor, offset): a (value, anchor) one gets offset 0 —
            # padded to None it broke the drawing when it stuck: no guide,
            # no label (his screen, 2026-10-12)
            magnets = list(raw) if point else [
                (float(m[0]), m[1] if len(m) > 1 else None,
                 float(m[2]) if len(m) > 2 and m[2] is not None else 0.0)
                if isinstance(m, tuple) else (float(m), None, 0.0)
                for m in raw]
        except Exception:  # noqa: BLE001 — without magnets, then
            magnets = []
        magnets = _nearest(magnets, g.p, point)
        self.drag = {"kind": t[0], "id": t[1], "g": g, "t0": t0,
                     "press": (x, y), "moved": False, "carry": False,
                     "v": (0.0, 0.0) if point else
                     (g.base if g.mode == "size" else 0.0),
                     "doc": None, "why": None, "fine": False,
                     "magnets": magnets, "stuck": False, "anchor": None,
                     "anchors": []}
        self._typed = ""
        ring = getattr(self.owner, "radial", None)
        if ring is not None and ring.isVisible():
            ring.dismiss()
        self._on().setFocus()

    def _follow_point(self, x, y, fine: bool) -> None:
        """A corner free on its plane: onto a point (another corner, a
        wall's end) — else each way on its own: lined up with a corner of
        its own outline (a guide each), else by steps."""
        d = self.drag
        g = d["g"]
        d["mouse"] = (x, y)
        if d.get("lock") == "z":          # ↑: up / down, whole
            t = axis_param(self._px, g.p, (0.0, 0.0, 1.0), (x, y))
            if t is None:
                return
            step = FINE if fine else STEP
            dz = round(round((t - d["zt0"]) / step) * step, 4)
            d["fine"], d["stuck"], d["anchors"] = fine, False, []
            self._set((0.0, 0.0, dz))
            return
        st = plane_param(self._px, g.p, g.axis, g.extra.get("e2", E2), (x, y))
        if st is None:
            return
        raw = (st[0] - d["t0"][0], st[1] - d["t0"][1])
        if d.get("lock") == "x":          # →: its own first way only
            raw = (raw[0], 0.0)
        elif d.get("lock") == "y":        # ←: the other
            raw = (0.0, raw[1])
        ppm = max(_span(self._px, g.p, g.axis),
                  _span(self._px, g.p, g.extra.get("e2", E2)))
        tol = MAGNET_PX / ppm if ppm > 0 else 0.0
        pts = [m for m in d["magnets"] if m[0] == "pt"
               and math.dist(m[1], raw) <= tol]
        anchors = []
        # onto a LINE at any angle — a wall's face (a column's corner,
        # C1 12/11/2026): ("ln", (px, py, ux, uy), anchor) in the grip's
        # own ways; the nearest point of it, exactly
        lns = []
        if not pts and d.get("lock") is None:
            for m in d["magnets"]:
                if m[0] != "ln":
                    continue
                px_, py_, ux, uy = m[1]
                k = (raw[0] - px_) * ux + (raw[1] - py_) * uy
                foot = (px_ + ux * k, py_ + uy * k)
                if math.dist(foot, raw) <= tol:
                    lns.append((math.dist(foot, raw), foot, m[2]))
        if pts:          # onto a point: its diamond marks it (no line)
            best = min(pts, key=lambda m: math.dist(m[1], raw))
            v = (round(best[1][0], 6), round(best[1][1], 6))
            stuck = True
            anchors.append(best[2])
        elif lns:
            _dd, foot, A = min(lns, key=lambda x: x[0])
            v = (round(foot[0], 6), round(foot[1], 6))
            stuck = True
            anchors.append(A)
        else:
            step = FINE if fine else STEP
            v = [round(round(c / step) * step, 4) for c in raw]
            stuck = False
            for i, way in ((0, "x"), (1, "y")):
                if d.get("lock") in ("x", "y") and d["lock"] != way:
                    continue              # locked: the other way stays 0
                near = [m for m in d["magnets"] if m[0] == way
                        and abs(m[1] - raw[i]) <= tol]
                if near:
                    best = min(near, key=lambda m: abs(m[1] - raw[i]))
                    v[i] = round(best[1], 4)
                    anchors.append(best[2])
                    stuck = True
            v = tuple(v)
        d["fine"], d["stuck"] = fine, stuck
        d["anchor"], d["anchors"] = None, [a for a in anchors if a]
        d["onpoint"] = bool(pts)
        self._set(v)

    def _follow(self, x, y, fine: bool) -> None:
        d = self.drag
        if d["g"].mode == "point":
            self._follow_point(x, y, fine)
            return
        t = axis_param(self._px, d["g"].p, d["g"].axis, (x, y))
        if t is None:
            return
        d["fine"] = fine
        g = d["g"]
        raw = (g.base if g.mode == "size" else 0.0) + t - d["t0"]
        ppm = _span(self._px, g.p, g.axis)          # px per metre there
        near = [m for m in d["magnets"]
                if ppm > 0 and abs(m[0] - raw) * ppm <= MAGNET_PX]
        if near:       # on another wall / lined up with an opening: exactly
            best = min(near, key=lambda m: abs(m[0] - raw))
            d["stuck"], d["anchor"], d["off"] = True, best[1], best[2]
            self._set(best[0])
        else:
            d["stuck"], d["anchor"] = False, None
            self._set(snapped(g, t - d["t0"], fine))

    def _set(self, v) -> None:
        d = self.drag
        if d["doc"] is not None and v == d["v"]:
            return
        doc, why = self.owner.grip_value(d["kind"], d["id"], d["g"], v)
        if why:
            d["why"] = why               # it stops at the last good place
            got = None if isinstance(v, tuple) else self._limit(v)
            if got is not None and (got[0] != d["v"] or d["doc"] is None):
                d["v"], d["doc"] = got   # … the LAST one: right at the limit
                self.owner.grip_live(got[1])
        else:
            d["why"], d["v"], d["doc"] = None, v, doc
            self.owner.grip_live(doc)
        self._refresh()

    def _limit(self, v: float):
        """(value, doc) — the furthest good value from the last good one
        towards a refused ``v``, to the step; None: no step further. Found
        once each way (≈ 7 tries) and kept: the mouse went past the limit
        fast and it stayed where it started, «+0.00 m» and the why (his
        test, 2026-10-15: Wall 15 stopped by «Door 1» 4.5 m on)."""
        d = self.drag
        good = d["v"]
        way = 1 if v > good else -1
        lims = d.setdefault("lims", {})
        if way in lims:
            lv, ldoc = lims[way]
            if (v - lv) * way >= 0:
                return None if ldoc is None else (lv, ldoc)
        step = FINE if d.get("fine") else STEP
        lo, hi, ldoc = good, v, None
        for _i in range(9):
            mid = round(round((lo + hi) / 2 / step) * step, 4)
            if mid in (lo, hi):
                break
            doc, why = self.owner.grip_value(d["kind"], d["id"], d["g"], mid)
            if why:
                hi = mid
            else:
                lo, ldoc = mid, doc
        lims[way] = (lo, ldoc)           # (ldoc None: already at it)
        return None if ldoc is None else (lo, ldoc)

    def _drop(self) -> None:
        d, self.drag = self.drag, None
        self._typed = ""
        if d and d["doc"] is not None:
            g = d["g"]
            self.owner.grip_store(d["doc"], d["kind"], d["id"],
                                  label(g, d["v"]))
        else:
            self.owner.grip_back()
        self._refresh()

    def cancel(self) -> None:
        if self.drag is not None:
            self.drag = None
            self._typed = ""
            self.owner.grip_back()
            self._refresh()

    # -- events -----------------------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:  # noqa: C901 — one switch
        t = event.type()
        try:
            if t in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease,
                     QEvent.MouseMove, QEvent.MouseButtonDblClick):
                self._v = None if obj is self.owner.viewport else obj
            if t == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                p = event.position()
                if self.drag is not None:          # carried: this click drops it
                    self._follow(p.x(), p.y(), bool(
                        event.modifiers() & Qt.ShiftModifier))
                    self._drop()
                    self.eat_release = True
                    return True
                tg, g = self._grip_at(p.x(), p.y())
                if g is None:
                    return False
                self._start(tg, g, p.x(), p.y())
                if event.modifiers() & Qt.ShiftModifier and \
                        g.key in ("h0", "h1"):
                    # Shift when taken: the joined wall's end goes too
                    from dataclasses import replace
                    self.drag["g"] = replace(g, extra=dict(g.extra,
                                                           carry=True))
                self.eat_release = True
                return True
            if t == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                if self.drag is not None and not self.drag["carry"]:
                    if self.drag["moved"]:
                        self._drop()
                    else:                          # a click: it is carried
                        self.drag["carry"] = True
                    self.eat_release = False
                    return True
                if self.eat_release:
                    self.eat_release = False
                    return True
                return False
            if t == QEvent.MouseMove:
                p = event.position()
                if self.drag is not None:
                    d = self.drag
                    if not d["moved"] and math.dist(d["press"], (p.x(), p.y())) \
                            >= DRAG_PX:
                        d["moved"] = True
                    if d["moved"] or d["carry"]:
                        self._follow(p.x(), p.y(), bool(
                            event.modifiers() & Qt.ShiftModifier))
                    return True
                _tg, g = self._grip_at(p.x(), p.y())
                k = g.key if g else None
                if k != self.hot:
                    self.hot = k
                    self._refresh()
                return False
            if t == QEvent.MouseButtonDblClick and self.drag is not None:
                self.cancel()        # a double click on a grip: nothing
                self.eat_release = True
                return True
            if t == QEvent.ShortcutOverride and self.drag is not None:
                event.accept()       # its keys (digits, «c», «m»): ours
                return True
            if t in (QEvent.ShortcutOverride, QEvent.KeyPress) \
                    and self.drag is None and self.hot \
                    and event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
                # Delete with the pointer on a grip: that grip's own
                # (a guard's side → a gap) — not the whole element
                from PySide6.QtGui import QCursor
                p = self._on().mapFromGlobal(QCursor.pos())
                tg, g = self._grip_at(p.x(), p.y())   # still on it
                fn = getattr(self.owner, "grip_delete", None)
                if tg and g is not None and g.key == self.hot \
                        and fn is not None \
                        and fn(tg[0], tg[1], g.key, t == QEvent.KeyPress):
                    event.accept()
                    return True
            if t == QEvent.KeyPress and self.drag is not None:
                return self._key(event)
        except Exception:  # noqa: BLE001 — never break the host's mouse
            from . import compat
            compat.log_error("grips")
            self.drag = None
        return False

    def _key(self, event) -> bool:
        k = event.key()
        if k == Qt.Key_Escape:
            self.cancel()
            return True
        d = self.drag
        locks = {Qt.Key_Up: "z", Qt.Key_Right: "x", Qt.Key_Left: "y"}
        if k in locks and d["g"].mode == "point" and not self._typed:
            # the host's own Move keys: ↑ = up / down (blue), → / ← = one
            # way only — again: free
            want = locks[k]
            if want == "z" and not d["g"].extra.get("z"):
                return True
            d["lock"] = None if d.get("lock") == want else want
            if d["lock"] == "z":
                m = d.get("mouse") or d["press"]
                t = axis_param(self._px, d["g"].p, (0.0, 0.0, 1.0), m)
                d["zt0"] = t or 0.0
                self._set((0.0, 0.0, 0.0))
            elif d.get("mouse"):
                self._follow_point(*d["mouse"], d.get("fine", False))
            self._refresh()
            return True
        if k in (Qt.Key_Return, Qt.Key_Enter):
            from .library import parse_measure
            g = self.drag["g"]
            typed, self._typed = self._typed.strip(), ""
            if self.drag["kind"] == "opening" and g.key == "pos"                     and typed[:1] not in "+-":
                # (PLANO_COTAS_ABERTURAS.md) no sign: the edge that far
                # from the hot dimension's corner — «…c»: the centre
                v = self._opening_typed(typed)
                if v is None:
                    self._not_a_measure(typed)
                    return True
                self.drag["stuck"], self.drag["anchor"] = False, None
                self._set(v)
                if self.drag["why"] is None:
                    self._drop()
                else:
                    from . import compat
                    compat.flash(self.owner.viewport, self.drag["why"], 3000)
                return True
            v = parse_measure(typed, "m" if self.drag["kind"] == "opening"
                              else "len")
            if v is None:
                self._not_a_measure(typed)
                return True
            if g.extra.get("per") or g.extra.get("chord"):
                # a slab's rounded corner / arc (curved.py, F1): the RADIUS
                # typed, the grip's own value made of it
                v = radius_to_grip(g, abs(v), self.drag["v"])
                if v is None:
                    from . import compat
                    compat.flash(self.owner.viewport, "An arc on this side "
                                 "needs a radius of " + compat.fmt_len(
                                     g.extra["chord"] / 2) + " at least",
                                 4000)
                    return True
            if g.mode == "point":       # that far, the way it is going
                cur = self.drag["v"]
                L = math.hypot(*cur)
                if L < 1e-9:
                    return True
                v = tuple(round(c / L * abs(v), 4) for c in cur)
                self.drag["stuck"], self.drag["anchors"] = False, []
                self._set(v)
                if self.drag["why"] is None:
                    self._drop()
                return True
            if g.mode == "move" and typed[:1] not in "+-":
                # a distance: the way the mouse went (a sign typed: that way)
                v = math.copysign(abs(v), self.drag["v"] or 1.0)
            self.drag["stuck"], self.drag["anchor"] = False, None
            self._set(round(v, 4))
            if self.drag["why"] is None:
                self._drop()
            else:
                from . import compat
                compat.flash(self.owner.viewport, self.drag["why"], 3000)
            return True
        if k == Qt.Key_Backspace:
            self._typed = self._typed[:-1]
            self._refresh()
            return True
        s = event.text()
        # digits, a unit (cm / mm / m), feet and inches (2'6 1/2")
        # (+: a move that way — «+0.10» — 2026-10-25)
        if s and (s.isdigit() or s in ".,+-/'\" " or s.lower() in "cmftin"):
            self._typed += s
            self._refresh()
            return True
        return True                     # nothing else while a grip moves

    # -- a door's / window's dimensions (opendims) --------------------------------------
    def _opening_dims(self, oid: str, v: float = 0.0):
        """(wall, face, z0, pos, w, lo, hi) of opening ``oid`` moved ``v``
        along its wall — its dimensions on the wall's inside face — or None.
        The face's bays are kept while the level's walls stay the same."""
        from . import opendims as D, structure as S
        doc = self.owner.doc()
        o = next((x for x in doc.get("openings") or [] if x["id"] == oid),
                 None)
        w = o and next((x for x in doc["walls"] if x["id"] == o["wall"]),
                       None)
        if not w or not straight(w):
            return None
        walls = [x for x in doc["walls"] if x["level"] == w["level"]]
        face = -1.0 if float(w.get("side", 1)) < 0 else 1.0
        pos = float(o["pos"]) + v
        key = (w["id"], face, repr([(x.get("a"), x.get("b"), x.get("t"),
                                     x.get("side"), x.get("align"))
                                    for x in walls]))
        cache = self.__dict__.setdefault("_bays", {})
        bay = next(((b0, b1) for b0, b1 in cache.get(key, ())
                    if b0 - 1e-6 <= pos <= b1 + 1e-6), None)
        if bay is None:
            bay = S.wall_bay({"walls": walls}, w, pos, face)
            if len(cache) > 64:
                cache.clear()
            cache.setdefault(key, []).append(bay)
        lo, hi = D.refs(walls, w, pos, face, doc.get("openings") or [],
                        skip=oid, bay=bay)
        z0 = None
        t = self._targets()
        for g in (t[2] if t else ()):
            if g.key == "pos":
                z0 = g.p[2] - float(o.get("sill", 0.0)) - float(o["h"]) / 2
        if z0 is None:
            return None
        return w, face, z0, pos, float(o["w"]), lo, hi

    def _not_a_measure(self, typed: str) -> None:
        """A typed measure that cannot be read + Enter: SAID, the drag goes
        on (audit 20/11/2026, #12 — the text was dropped without a word).
        Nothing typed (Enter alone): nothing to say."""
        if not typed:
            return
        from . import compat
        from .i18n import tr
        how = "3'6\" · 42\"" if compat.imperial() else "1.20 · 120 cm · 1200 mm"
        compat.flash(self.owner.viewport, tr(
            "«{t}» is not a measure — type it as {how}", t=typed, how=how),
            4000)

    def _opening_typed(self, typed: str):
        """The middle grip's move for a typed distance (no sign), or None."""
        from . import opendims as D
        dims = self._opening_dims(self.drag["id"], self.drag["v"] or 0.0)
        if dims is None:
            return None
        _w, _f, _z, pos, ow, lo, hi = dims
        got = D.parse(typed, hi - lo)
        if got is None:
            return None
        base = pos - (self.drag["v"] or 0.0)
        new = D.pos_for(got[0], D.hot_side(pos, lo, hi), lo, hi, ow, got[1])
        return round(new - base, 4)

    def _draw_opening_dims(self, viewport, painter, t) -> None:
        from . import opendims as D
        d = self.drag
        moving = d is not None and d["g"].key == "pos"
        if d is not None and not moving:
            return                       # a size grip: its own value shows
        dims = self._opening_dims(t[1], d["v"] if moving else 0.0)
        if dims is None:
            return
        w, face, z0, pos, ow, lo, hi = dims
        D.draw(viewport, painter, w, face, z0, pos, ow, lo, hi,
               D.hot_side(pos, lo, hi) if moving else None,
               self._typed if moving else "")

    # -- drawn over the view ------------------------------------------------------------
    def draw(self, viewport, painter) -> None:
        """Over each view, by that view's own camera."""
        was, self._v = self._v, (None if viewport is self.owner.viewport
                                 else viewport)
        try:
            self._draw(viewport, painter)
        finally:
            self._v = was

    def _draw(self, viewport, painter) -> None:
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QFont, QPen
        t = self._targets()
        if not t:
            return
        d = self.drag
        grips = t[2]
        if d is not None:     # the moving one: where its value puts it
            g = d["g"]
            if g.mode == "point":
                e2 = g.extra.get("e2", E2)
                a, b = d["v"][0], d["v"][1]
                dz = d["v"][2] if len(d["v"]) > 2 else 0.0
                moved = tuple(g.p[i] + g.axis[i] * a + e2[i] * b
                              + (dz if i == 2 else 0.0) for i in range(3))
            else:
                off = d["v"] - g.base if g.mode == "size" else d["v"]
                moved = (g.p[0] + g.axis[0] * off, g.p[1] + g.axis[1] * off,
                         g.p[2] + g.axis[2] * off)
            grips = [Grip(g.key, moved, g.axis, g.base, g.mode, g.arrow,
                          g.tip, g.extra)]
        if t[0] == "opening":
            try:
                self._draw_opening_dims(viewport, painter, t)
            except Exception:  # noqa: BLE001 — never break the host's paint
                from . import compat
                compat.log_error("opening dims")
        painter.save()
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        try:
            for g in grips:
                if not seen(self._px, g):
                    continue
                x, y = self._px(*g.p)
                hot = d is not None or g.key == self.hot
                ink = QColor(HOT if hot else DOT)
                if g.arrow:
                    self._arrow(painter, g, x, y, ink, hot)
                    continue
                r = HOT_HALF_PX if hot else HALF_PX
                painter.setPen(QPen(QColor(OUTLINE), 1.2))
                painter.setBrush(ink)
                if g.extra.get("shape") == "circle":     # a move: round
                    r += 1.5
                    painter.drawEllipse(QRectF(x - r, y - r, 2 * r, 2 * r))
                else:
                    painter.drawRect(QRectF(x - r, y - r, 2 * r, 2 * r))
            try:          # the guides — a failure never takes the label
                for A in (d or {}).get("anchors") or ():  # a corner's guides
                    self._guide(painter, A, grips[0].p)
                if d is not None and d.get("anchor") is not None:
                    g, k = grips[0], d.get("off") or 0.0
                    self._guide(painter, d["anchor"],
                                (g.p[0] + g.axis[0] * k,
                                 g.p[1] + g.axis[1] * k,
                                 g.p[2] + g.axis[2] * k))
            except Exception:  # noqa: BLE001
                from . import compat
                compat.log_error("grips guide")
            if d is not None:
                g = grips[0]
                q = self._px(*g.p)
                if q:
                    text = self._typed + "_" if self._typed else \
                        label(d["g"], d["v"])
                    if d["why"]:
                        text += f"  ·  {d['why']}"
                    elif d.get("stuck") and not self._typed:
                        text += "  ·  joins" if d.get("onpoint") else (
                            "  ·  lined up" if (d.get("anchor")
                                                or d.get("anchors"))
                            else "  ·  joins")
                    if d["g"].extra.get("carry") and not self._typed:
                        text += "  ·  with the joined wall"
                    if d.get("lock") and not self._typed:
                        text += {"z": "  ·  up / down (↑)",
                                 "x": "  ·  locked (→)",
                                 "y": "  ·  locked (←)"}[d["lock"]]
                    elif d["g"].extra.get("z") and not self._typed:
                        text += "  ·  ↑ = up / down"
                    f = QFont(painter.font())
                    f.setPointSizeF(9.5)
                    f.setBold(True)
                    painter.setFont(f)
                    fm = painter.fontMetrics()
                    wpx = fm.horizontalAdvance(text) + 12
                    box = QRectF(q[0] + 12, q[1] - 26, wpx, 20)
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor(30, 34, 40))
                    painter.drawRoundedRect(box, 4, 4)
                    painter.setPen(QColor("#ffb27a" if d["why"] else "#ffffff"))
                    painter.drawText(box, Qt.AlignCenter, text)
        except Exception:  # noqa: BLE001 — never break the host's paint
            paintlog.failed()
        painter.restore()

    def _guide(self, painter, anchor, p) -> None:
        """The temporary alignment guide: dashed, from what it lines up
        with to the grip, a small diamond on that point."""
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor, QPen, QPolygonF
        a, b = self._px(*anchor), self._px(*p)
        if not a or not b:
            return
        ink = QColor(GUIDE)
        pen = QPen(ink, 1.6, Qt.DashLine)
        painter.setPen(pen)
        painter.drawLine(QPointF(*a), QPointF(*b))
        painter.setPen(Qt.NoPen)
        painter.setBrush(ink)
        r = 4.5
        painter.drawPolygon(QPolygonF([
            QPointF(a[0], a[1] - r), QPointF(a[0] + r, a[1]),
            QPointF(a[0], a[1] + r), QPointF(a[0] - r, a[1])]))

    def _arrow(self, painter, g, x, y, ink, hot) -> None:
        """A move across: a FAT double arrow along its axis, outlined in
        white (seen on any face — his ask, 2026-10-15)."""
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor, QPen, QPolygonF
        e = self._arrow_way(g, x, y)
        if e is None:
            return
        ex, ey = e
        nx, ny = -ey, ex
        arm = ARROW_ARM + (2 if hot else 0)
        head = ARROW_HEAD + (1 if hot else 0)
        wide = head * 0.85                 # the head's half width
        shaft = 6.0 if hot else 5.0
        heads = []
        for s in (1, -1):
            tx, ty = x + s * ex * (arm + head), y + s * ey * (arm + head)
            bx, by = x + s * ex * arm, y + s * ey * arm
            heads.append(QPolygonF([
                QPointF(tx, ty), QPointF(bx + nx * wide, by + ny * wide),
                QPointF(bx - nx * wide, by - ny * wide)]))
        a = QPointF(x - ex * arm, y - ey * arm)
        b = QPointF(x + ex * arm, y + ey * arm)
        # the white outline first, then the colour over it
        out = QColor(OUTLINE)
        painter.setPen(QPen(out, shaft + 2.4, Qt.SolidLine, Qt.FlatCap))
        painter.drawLine(a, b)
        painter.setPen(QPen(out, 2.4, Qt.SolidLine, Qt.SquareCap,
                            Qt.MiterJoin))
        painter.setBrush(out)
        for h in heads:
            painter.drawPolygon(h)
        painter.setPen(QPen(ink, shaft, Qt.SolidLine, Qt.FlatCap))
        painter.drawLine(a, b)
        painter.setPen(Qt.NoPen)
        painter.setBrush(ink)
        for h in heads:
            painter.drawPolygon(h)


def label(g: Grip, v) -> str:
    """(In the document's unit — feet / inches too: compat.fmt_len.)"""
    from . import compat
    if g.mode == "point":
        if len(v) > 2 and v[2]:
            return f"{compat.fmt_level(v[2])} ↑"
        return compat.fmt_len(math.hypot(*v))
    if g.mode == "move":
        return compat.fmt_level(v)
    if g.extra.get("per"):              # a rounded corner: its radius
        return "R " + compat.fmt_len(max(0.0, v) / float(g.extra["per"]))
    if g.extra.get("chord"):            # an arc side: its radius
        s = float(g.extra["chord"]) / 2
        if abs(v) < 1e-4:
            return "straight"
        return "R " + compat.fmt_len((s * s + v * v) / (2 * abs(v)))
    return compat.fmt_len(v)


def radius_to_grip(g: Grip, R: float, now):
    """A typed RADIUS → the grip's value: a rounded corner's distance off
    its corner (R · per), an arc's sagitta (the short arc, on the side it
    bulges now) — None when the arc can't have that radius."""
    if g.extra.get("per"):
        return R * float(g.extra["per"])
    if R < 1e-6:
        return 0.0
    s = float(g.extra["chord"]) / 2
    if R < s - 1e-9:
        return None
    h = R - math.sqrt(max(0.0, R * R - s * s))
    return math.copysign(h, now if now else (g.base or 1.0))
