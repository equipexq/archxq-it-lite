# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""DORMERS — R5 lot 3 of PLANO_TELHADOS_2.md (07/12/2026, his go: «Podemos
seguir para o Dormer agora?»).

A dormer belongs to the roof it stands on (``dorm`` in the roof's record,
as its chimneys — roofchim.py): clicked on a slope with the roof bar's
«Dormer», it stands there, its front square to the slope's eaves:

* its **front** — a wall with the LIBRARY'S window in it (the window card
  chosen in the library, built as in any wall: structure.opening_parts),
  its sill SILL over the roof;
* its two **cheeks** (the side walls), back up the slope to where its roof
  meets the roof;
* its own **roof** — Gable (its slopes as the roof's), Shed (falling to
  its front at 15°, at least 5° under the slope) or Flat —, past its walls by OV, cut
  EXACTLY by the roof's slope (1 mm over it: nothing coplanar);
* the roof cut under it by R1's engine (closed, its rafters trimmed, a
  truss never cut — refused at the click), 1 mm round its walls.

Its walls stand on the roof's UNDERSIDE (on its rafters, as on site).

The record, each one: {"x", "y" (the middle of its front's outer face, in
plan), "a" (°, along its front), "k" ("gable" | "shed" | "flat"), "w" (m,
its width over its walls), "h" (m, its front over the roof — up to its
eaves), "p" (°, its roof's pitch — None: Auto), "win" (its window: an
opening record without a wall)}.
Pure geometry (no Qt): the Lite builds a Pro file's dormers."""
from __future__ import annotations

import math

KINDS = ("gable", "shed", "flat")
#: the widths it is offered in (m, over its walls)
WIDTHS = (1.20, 1.60, 2.00, 2.40)
DEFAULTS = {"k": "gable", "w": 1.60}
W_RANGE = (0.80, 5.00)
H_RANGE = (0.70, 3.50)
P_RANGE = (0.0, 60.0)
TW = 0.12                # m, its walls
DT = 0.15                # m, its roof (square to it)
OV = 0.20                # m, its roof past its walls (front and sides)
SILL = 0.20              # m, its window's sill over the roof
HEAD = 0.20              # m, its front over its window
MIN_SLOPE = 15.0         # °, a slope it goes on
SHED_AUTO = 15.0         # °, a shed one's roof (Auto: tiles, shingles)
SHED_MIN = 5.0           # °, … always this much under the slope
GABLE_PITCH = (20.0, 50.0)   # °, a gable one's Auto: the slope's, in this
EDGE = 0.10              # m, kept off its slope's edges
EPS = 0.001              # m, nothing coplanar
#: its walls' colour (the «Dormer walls» part — materials.roof_part)
WALL_COLOR = (0.84, 0.81, 0.76, 1.0)
WHY_GLASS = "A glass roof takes no dormer — make it Solid first"
WHY_FLAT = "A dormer goes on a pitched slope — 15° at least"
WHY_FIT = "It does not fit on that slope — move it, or make it smaller"
WHY_NEAR = ("It runs into another dormer, chimney or roof window — 5 cm "
            "apart at least")


def _clamp(v, lo, hi, d):
    try:
        return min(max(float(v), lo), hi)
    except (TypeError, ValueError):
        return d


def clean_win(win) -> dict:
    """Its window, as any window's record (model._openings) — no wall, no
    place; a shop window is a fixed one here."""
    from . import model as M
    raw = dict(win) if isinstance(win, dict) else {}
    if "oshape" in raw:
        # the library's bar: its SHAPE is «oshape» there («shape»: how it
        # is drawn — on a wall…); a record's is «shape»
        raw["shape"] = raw.pop("oshape")
    raw.update(kind="window", wall="D", pos=0.0)
    if raw.get("op") == "shop":
        raw["op"] = "fixed"
    got = M._openings([raw], {"D"})
    if not got:
        got = M._openings([{"kind": "window", "wall": "D", "pos": 0.0,
                            "w": 0.80, "h": 1.00, "sill": 0.0}], {"D"})
    return {k: v for k, v in got[0].items()
            if k not in ("wall", "pos", "id", "name", "sill")}


def clean_one(d: dict) -> dict | None:
    """One dormer's keys, kept in range — None: not a dormer."""
    try:
        x, y = round(float(d["x"]), 4), round(float(d["y"]), 4)
    except (TypeError, ValueError, KeyError):
        return None
    win = clean_win(d.get("win"))
    w = _clamp(d.get("w"), *W_RANGE, DEFAULTS["w"])
    out = {"x": x, "y": y,
           "a": round(_clamp(d.get("a"), -360.0, 360.0, 0.0), 3),
           "k": d.get("k") if d.get("k") in KINDS else DEFAULTS["k"],
           "w": round(w, 4),
           "h": round(_clamp(d.get("h"), *H_RANGE, auto_h(win)), 4),
           "p": None if d.get("p") is None
           else round(_clamp(d.get("p"), *P_RANGE, 30.0), 3),
           "win": win}
    return out


def clean(lst) -> list:
    return [g for g in (clean_one(d) for d in lst or []
                        if isinstance(d, dict)) if g is not None]


def auto_h(win: dict) -> float:
    """Its front's height for its window: sill + window + head."""
    try:
        wh = float(win["h"])
    except (TypeError, ValueError, KeyError):
        wh = 1.0
    return min(max(SILL + wh + HEAD, H_RANGE[0]), H_RANGE[1])


def auto_w(win: dict, w: float) -> float:
    """At least as wide as its window wants (its walls + 5 cm each side)."""
    try:
        ww = float(win["w"])
    except (TypeError, ValueError, KeyError):
        ww = 0.8
    return min(max(float(w), ww + 2 * TW + 0.10, W_RANGE[0]), W_RANGE[1])


def label(d) -> str:
    return f"{round(float(d['w']) * 100)}"


# ── its frame ─────────────────────────────────────────────────────────────

class Frame:
    """Where a dormer stands: F(u, v, z) → world (u along its front, v up
    the slope, level, from its front's outer face; z as is), the slope's
    underside U(v) and top M(v) under it, its heights and its pitch."""

    def __init__(self, d: dict, pl):
        a = math.radians(float(d.get("a", 0.0)))
        self.e1 = (math.cos(a), math.sin(a))
        self.up = (-math.sin(a), math.cos(a))
        self.x, self.y = float(d["x"]), float(d["y"])
        self.pl = pl
        self.U0 = pl.z(self.x, self.y)
        self.g = pl.z(self.x + self.up[0], self.y + self.up[1]) - self.U0
        self.dz = pl.dz
        self.M0 = self.U0 + self.dz
        self.k = d.get("k", "gable")
        self.w = float(d["w"])
        self.h = float(d["h"])
        self.ze = self.M0 + self.h                 # its eaves (walls' top)
        slope = math.degrees(math.atan(max(self.g, 0.0)))
        p = d.get("p")
        if self.k == "gable":
            p = min(max(slope, GABLE_PITCH[0]), GABLE_PITCH[1]) \
                if p is None else float(p)
            self.t = math.tan(math.radians(min(max(p, 0.0), 60.0)))
        elif self.k == "shed":
            top = max(slope - SHED_MIN, 0.0)
            p = SHED_AUTO if p is None else float(p)
            self.t = math.tan(math.radians(min(max(p, 0.0), top)))
        else:
            self.t = 0.0

    def F(self, u, v, z):
        return (self.x + u * self.e1[0] + v * self.up[0],
                self.y + u * self.e1[1] + v * self.up[1], z)

    def U(self, v):
        return self.U0 + v * self.g

    def M(self, v):
        return self.M0 + v * self.g

    def P(self, u, v):
        """Its roof's underside over (u, v)."""
        if self.k == "gable":
            return self.ze + (self.w / 2 - abs(u)) * self.t
        if self.k == "shed":
            return self.ze + v * self.t
        return self.ze

    def back(self) -> float:
        """Where its cheeks end: its roof's underside meets the slope at
        their outer face."""
        run = self.g - (self.t if self.k == "shed" else 0.0)
        return self.h / run if run > 1e-6 else 1e3

    def section(self):
        """(its roof's section at its front edge [(u, z)], v there, the
        rise along v)."""
        W = self.w / 2 + OV
        vf = -OV
        if self.k == "gable":
            T = DT * math.sqrt(1.0 + self.t * self.t)
            lo = self.ze - OV * self.t
            r = self.ze + self.w / 2 * self.t
            return ([(-W, lo), (0.0, r), (W, lo), (W, lo + T), (0.0, r + T),
                     (-W, lo + T)], vf, 0.0)
        T = DT * math.sqrt(1.0 + self.t * self.t)
        z = self.P(0.0, vf)
        return ([(-W, z), (W, z), (W, z + T), (-W, z + T)], vf, self.t)

    def hits(self):
        """[(u, z, t)]: each section point carried up its roof until it
        meets the slope (1 mm over it)."""
        sec, vf, rise = self.section()
        run = self.g - rise
        out = []
        for u, z in sec:
            t = (z - self.M0 - EPS - vf * self.g) / run if run > 1e-9 \
                else 1e3
            out.append((u, z, t))
        return out


def frame(d, planes):
    """Its Frame — None: it stands on no slope."""
    from . import roofcut as RC
    pl = RC.plane_at(planes, float(d["x"]), float(d["y"]))
    return None if pl is None else Frame(d, pl)


# ── its plan ──────────────────────────────────────────────────────────────

def _plan(fr, u0, u1, v0, v1):
    from shapely.geometry import Polygon
    return Polygon([fr.F(u, v, 0.0)[:2] for u, v in
                    ((u0, v0), (u1, v0), (u1, v1), (u0, v1))])


def hole(fr):
    """What it opens in its roof: inside its walls' outer faces, 1 mm
    round (its front's and sides'), back to where its cheeks end."""
    hw = fr.w / 2 + EPS
    return _plan(fr, -hw, hw, -EPS, fr.back())


def outline(fr, grow: float = 0.0):
    """All of it in plan (its roof's overhangs too), grown by ``grow``."""
    W = fr.w / 2 + OV
    vb = max((t for _u, _z, t in fr.hits()), default=0.0) - OV
    return _plan(fr, -W - grow, W + grow, -OV - grow,
                 max(vb, fr.back()) + grow)


# ── its faces ─────────────────────────────────────────────────────────────

def _newell(loop):
    from .roofcut import _newell as N
    return N(loop)


def _loft(A, B, color, holes_a=(), holes_b=(), attrs=None) -> list:
    """A solid between loop A and loop B (as many points, each pair's
    sides flat), holes through both: A, B, the sides — turned out."""
    from .roofcut import _face
    na = _newell(A)

    def against(h):                 # a hole turns the other way round
        n = _newell(h)
        return n[0] * na[0] + n[1] * na[1] + n[2] * na[2] > 0
    flip = [against(h) for h in holes_a]
    holes_a = [list(reversed(h)) if f else list(h)
               for h, f in zip(holes_a, flip)]
    holes_b = [list(reversed(h)) if f else list(h)
               for h, f in zip(holes_b, flip)]
    rings = [(A, B)] + list(zip(holes_a, holes_b))
    out = [_face(color, na, list(A), [list(h) for h in holes_a]),
           _face(color, tuple(-v for v in na), list(B),
                 [list(h) for h in holes_b])]
    for ra, rb in rings:
        k = len(ra)
        for i in range(k):
            j = (i + 1) % k
            q = [ra[j], ra[i], rb[i], rb[j]]
            n = _newell(q)
            if abs(n[0]) + abs(n[1]) + abs(n[2]) < 1e-12:
                continue
            out.append(_face(color, n, q, []))
    # turned out: its volume positive (each face's area · a point of it)
    vol = 0.0
    for f in out:
        n = list(_newell(f["loop"]))
        for h in f.get("holes") or []:
            nh = _newell(h)
            n = [n[0] + nh[0], n[1] + nh[1], n[2] + nh[2]]
        p = f["loop"][0]
        vol += p[0] * n[0] + p[1] * n[1] + p[2] * n[2]
    if vol < 0:
        out = [dict(f, loop=list(reversed(f["loop"])),
                    holes=[list(reversed(h)) for h in f.get("holes") or []])
               for f in out]
    if attrs:
        out = [dict(f, attrs=dict(attrs)) for f in out]
    return out


def _window(fr, d):
    """(its window's record, as built — None: no room for one, its hole
    in its front [(u, z)])."""
    win = dict(d.get("win") or {})
    try:
        ww = min(float(win.get("w", 0.8)), fr.w - 2 * TW - 0.10)
        wh = min(float(win.get("h", 1.0)), fr.h - SILL - HEAD)
    except (TypeError, ValueError):
        return None, None
    if ww < 0.30 or wh < 0.30:
        return None, None
    o = dict(win, kind="window", pos=0.0, w=ww, h=wh, sill=SILL)
    from . import shapes as SH
    try:
        loop = SH.outline(o, fr.M0)
    except Exception:  # noqa: BLE001 — a plain rectangle then
        loop = None
    if loop is None:
        zs = fr.M0 + SILL
        loop = [(-ww / 2, zs), (ww / 2, zs), (ww / 2, zs + wh),
                (-ww / 2, zs + wh)]
    return o, [tuple(p) for p in loop]


def _front(fr, hole_uz) -> list:
    hw = fr.w / 2

    def ring(v):
        if fr.k == "gable":
            top = [(hw, fr.P(hw, v)), (0.0, fr.P(0.0, v)),
                   (-hw, fr.P(-hw, v))]
        else:
            top = [(hw, fr.P(hw, v)), (-hw, fr.P(-hw, v))]
        return [fr.F(u, v, z) for u, z in
                [(-hw, fr.U(v)), (hw, fr.U(v))] + top]
    holes_a = [[fr.F(u, 0.0, z) for u, z in hole_uz]] if hole_uz else []
    holes_b = [[fr.F(u, TW, z) for u, z in hole_uz]] if hole_uz else []
    return _loft(ring(0.0), ring(TW), WALL_COLOR, holes_a, holes_b)


def _cheeks(fr) -> list:
    out = []
    vc = fr.back() - EPS
    for s in (-1.0, 1.0):
        def ring(u):
            return [fr.F(u, v, z) for v, z in
                    ((TW, fr.U(TW)), (vc, fr.U(vc)), (vc, fr.P(u, vc)),
                     (TW, fr.P(u, TW)))]
        if vc - TW < 0.02:
            continue
        out += _loft(ring(s * fr.w / 2), ring(s * (fr.w / 2 - TW)),
                     WALL_COLOR)
    return out


def _roof(fr, color) -> list:
    sec, vf, rise = fr.section()
    A = [fr.F(u, vf, z) for u, z in sec]
    B = [fr.F(u, vf + t, z + t * rise) for u, z, t in fr.hits()]
    return _loft(A, B, color)


def ok(fr) -> bool:
    """It can be built: its roof reaches the slope behind its front, its
    cheeks have a length."""
    return fr.g > 1e-3 and all(t > OV + 0.05 for _u, _z, t in fr.hits()) \
        and fr.back() > TW + 0.05


def faces(d, planes, color=None) -> list:
    """One dormer's faces (the roof cut under it apart — roofcut): its
    walls, its window, its roof (``color``: the roof's covering)."""
    from . import structure as S
    from .walls import Seg
    fr = frame(d, planes)
    if fr is None or not ok(fr):
        return []
    o, hole_uz = _window(fr, d)
    out = _front(fr, hole_uz) + _cheeks(fr)
    out += _roof(fr, color or S.ROOF_COLOR)
    if o is not None:
        seg = Seg("line", p0=fr.F(0.0, TW / 2, 0.0)[:2],
                  p1=fr.F(1.0, TW / 2, 0.0)[:2])
        wall = {"t": TW, "side": 1, "align": "centre", "id": "",
                "height": "level"}
        try:
            parts = S.opening_parts(o, seg, fr.M0, wall)
        except Exception:  # noqa: BLE001 — its hole stays, glazed plain
            from . import compat as C
            C.log_error("dormer window")
            parts = []
        for f in parts:
            if isinstance(f, dict):
                a = dict(f.get("attrs") or {}, dwin=True)
                out.append(dict(f, attrs=a))
    return out


def cover_color(r: dict):
    """Its roof's colour: the roof's covering (its sheets on a metal
    one)."""
    from . import structure as S
    if r.get("cover") == "metal":
        return S.METAL_COLOR
    return S.ROOF_COLOR


# ── at the click ──────────────────────────────────────────────────────────

def placed(planes, x: float, y: float, opts: dict, win=None) -> tuple:
    """(a dormer at (x, y) — its front there, square to the slope's eaves,
    with the library's window ``win`` —, None) or (None, why)."""
    from . import roofcut as RC
    pl = RC.plane_at(planes, x, y)
    if pl is None:
        return None, "Click on a slope of a roof"
    if pl.angle < MIN_SLOPE:
        return None, WHY_FLAT
    e1, _e2, _n = pl.axes()
    a = math.degrees(math.atan2(e1[1], e1[0]))
    wc = clean_win(win)
    w = auto_w(wc, opts.get("w", DEFAULTS["w"]))
    d = clean_one({"x": x, "y": y, "a": a,
                   "k": opts.get("k", DEFAULTS["k"]), "w": w,
                   "h": auto_h(wc), "win": wc})
    return d, None


def redressed(d: dict, opts: dict, win=None) -> dict:
    """Dormer ``d`` as the bar and the library say now (clicked again with
    «Dormer»): its kind, its window, its width and front for it."""
    wc = clean_win(win) if win is not None else d.get("win")
    w = auto_w(wc, opts.get("w", d["w"]))
    return clean_one(dict(d, k=opts.get("k", d["k"]), w=w, h=auto_h(wc),
                          win=wc))


def at(r: dict, planes, x: float, y: float) -> int | None:
    """The index of roof ``r``'s dormer under plan point (x, y)."""
    from shapely.geometry import Point
    p = Point(x, y)
    for i, d in enumerate(r.get("dorm") or []):
        fr = frame(d, planes)
        if fr is not None and outline(fr).buffer(0.02).contains(p):
            return i
    return None


def footprints(r: dict, planes, skip=None) -> list:
    """The plans of what stands on roof ``r``: its dormers (not ``skip``),
    chimneys and roof windows — what another must keep off."""
    from shapely.geometry import Polygon
    from . import roofchim as CH
    from . import roofcut as RC
    out = []
    for d in r.get("dorm") or []:
        if d is skip:
            continue
        fr = frame(d, planes)
        if fr is not None:
            out.append(outline(fr))
    for c in r.get("chim") or []:
        if c is not skip:
            out.append(CH.outline(c))
    for w in r.get("rwin") or []:
        if w is skip:
            continue
        pl = RC.plane_at(planes, w["x"], w["y"])
        if pl is None:
            continue
        o3, e1, e2, _n = RC.window_frame(pl)
        rect = RC.window_rect(pl, w)
        out.append(Polygon([(o3[0] + a * e1[0] + b * e2[0],
                             o3[1] + a * e1[1] + b * e2[1])
                            for a, b in list(rect.exterior.coords)[:-1]]))
    return out


def why(r: dict, faces_, planes, d: dict, _seen=None) -> str | None:
    """Why dormer ``d`` cannot go in roof ``r`` (built as ``faces_``) —
    None: it can. (``_seen``: what ``fit`` keeps between its tries.)"""
    from . import roofcut as RC
    if r.get("kind") == "tower":        # (rooftower: nothing cut in it)
        from .rooftower import WHY as _TOWER_WHY
        return _TOWER_WHY
    if r.get("cover") == "glass":
        return WHY_GLASS
    fr = frame(d, planes)
    if fr is None:
        return "Click on a slope of a roof"
    if fr.pl.angle < MIN_SLOPE:
        return WHY_FLAT
    if not ok(fr):
        return WHY_FIT
    seen = {} if _seen is None else _seen
    room = seen.get(id(fr.pl))
    if room is None:
        room = seen[id(fr.pl)] = fr.pl.poly.buffer(-EDGE, join_style=2) \
            .buffer(1e-6)
    if room.is_empty or not room.contains(outline(fr)):
        return WHY_FIT
    mine = outline(fr, 0.05)
    others = seen.get("others")
    if others is None:
        others = seen["others"] = footprints(r, planes, skip=d)
    if any(g.intersects(mine) for g in others):
        return WHY_NEAR
    if RC._trussed(r) and RC._hits(faces_, hole(fr), RC.PLAN, None,
                                   RC._rafter_color()):
        return RC.TRUSS_WHY
    return None


#: how far ``fit`` slides a dormer to find it room (m: down its slope,
#: each way along it) and its step
SLIDE_DOWN, SLIDE_ALONG, SLIDE_STEP = 2.0, 1.0, 0.05


def fit(r: dict, faces_, planes, d: dict) -> tuple:
    """(dormer ``d`` — slid down its slope and along it, as little as it
    takes, when it does not fit there or runs into another —, None) or
    (None, why): the user's slip solved without a word (his rule)."""
    seen: dict = {}
    w0 = why(r, faces_, planes, d, seen)
    if w0 is None or w0 not in (WHY_FIT, WHY_NEAR):
        return (d, None) if w0 is None else (None, w0)
    fr = frame(d, planes)
    n_dn = int(round(SLIDE_DOWN / SLIDE_STEP))
    # (along: a whole width of it at least — off another one beside it)
    n_al = int(round(max(SLIDE_ALONG, fr.w + 2 * OV + 0.10) / SLIDE_STEP))
    tries = sorted(((i * SLIDE_STEP, j * SLIDE_STEP)
                    for i in range(0, n_dn + 1)
                    for j in range(-n_al, n_al + 1)),
                   key=lambda p: (p[0] * p[0] + p[1] * p[1], p[0]))
    from shapely.geometry import Point
    from shapely.prepared import prep
    here = prep(fr.pl.poly.buffer(1e-6))
    for dn, al in tries[1:]:
        x = d["x"] + al * fr.e1[0] - dn * fr.up[0]
        y = d["y"] + al * fr.e1[1] - dn * fr.up[1]
        if not here.contains(Point(x, y)):
            continue                      # (on its own slope only)
        nd = dict(d, x=round(x, 4), y=round(y, 4))
        w = why(r, faces_, planes, nd, seen)
        if w is None:
            return nd, None
        if w not in (WHY_FIT, WHY_NEAR):
            return None, w
    return None, w0


#: a dormer window's height when the library's is taller than a dormer
#: takes (his 3 m × 1.5 m sliding one, 12/12/2026)
FIT_WIN_H = 1.20


def fitted_win(win, w_bar: float) -> dict:
    """The library's window made to go in a dormer ``w_bar`` wide (over its
    walls): narrowed to it, no taller than FIT_WIN_H — its kind, leaves,
    glass and colours kept."""
    raw = dict(win) if isinstance(win, dict) else {}
    try:
        ww = float(raw.get("w", 0.8))
    except (TypeError, ValueError):
        ww = 0.8
    try:
        wh = float(raw.get("h", 1.0))
    except (TypeError, ValueError):
        wh = 1.0
    raw["w"] = round(max(min(ww, w_bar - 2 * TW - 0.10), 0.40), 4)
    raw["h"] = round(max(min(wh, FIT_WIN_H), 0.40), 4)
    return raw


def _smaller(opts: dict, win):
    """(bar, window) to try when the library's window makes the dormer too
    big for the slope: the bar's width with the window narrowed to it,
    then each narrower width the bar offers."""
    w0 = float(opts.get("w", DEFAULTS["w"]))
    yield dict(opts), fitted_win(win, w0)
    for w in sorted(WIDTHS, reverse=True):
        if w < w0 - 1e-6:
            yield dict(opts, w=w), fitted_win(win, w)


def placed_fit(r: dict, faces_, planes, x: float, y: float, opts: dict,
               win=None) -> tuple:
    """(a new dormer at the click — slid as little as it takes; when the
    library's window makes it too big for the slope, with that window
    made smaller —, None) or (None, why). The user's slip solved without
    a word (his rule): a 3 m sliding window chosen for the walls no longer
    refuses every dormer (found on the How-To 13 video, 12/12/2026)."""
    d, why0 = placed(planes, x, y, opts, win)
    if why0 is not None:
        return None, why0
    got, w = fit(r, faces_, planes, d)
    if w != WHY_FIT:
        return got, w
    for o2, w2 in _smaller(opts, win):
        d2, wy = placed(planes, x, y, o2, w2)
        if wy is not None:
            continue
        got2, w3 = fit(r, faces_, planes, d2)
        if w3 is None:
            return got2, None
    return None, WHY_FIT


def redressed_fit(rest: dict, faces_, planes, d: dict, opts: dict,
                  win=None) -> tuple:
    """Dormer ``d`` re-dressed as the bar and the library say (clicked
    again) and fitted — with a smaller window when the library's does not
    fit — (dormer, None) or (None, why)."""
    nd = redressed(d, opts, win)
    got, w = fit(rest, faces_, planes, nd)
    if w != WHY_FIT or win is None:
        return got, w
    for o2, w2 in _smaller(opts, win):
        got2, w3 = fit(rest, faces_, planes, redressed(d, o2, w2))
        if w3 is None:
            return got2, None
    return None, WHY_FIT


def walls_area(d, planes) -> float:
    """Its walls' outer faces (m²: front less its window, both cheeks) —
    for the quantities."""
    fr = frame(d, planes)
    if fr is None or not ok(fr):
        return 0.0
    from shapely.geometry import Polygon
    hw = fr.w / 2
    front = [(-hw, fr.M0)] + [(hw, fr.M0)] + (
        [(hw, fr.ze), (0.0, fr.P(0.0, 0.0)), (-hw, fr.ze)]
        if fr.k == "gable" else [(hw, fr.P(hw, 0.0)), (-hw, fr.P(-hw, 0.0))])
    a = Polygon(front).area
    _o, hole_uz = _window(fr, d)
    if hole_uz:
        a -= Polygon(hole_uz).area
    vb = fr.back()
    # each cheek: from its front up to where it meets the slope
    cheek = Polygon([(0.0, fr.M0), (vb, fr.M(vb)), (vb, fr.P(hw, vb)),
                     (0.0, fr.P(hw, 0.0))]).area
    return max(a, 0.0) + 2 * cheek


def counted(doc: dict, r: dict, li: dict) -> list:
    """[(dormer, its walls' m², its window (w, h) as built — None)] of roof
    ``r`` (its level ``li``: levels_info's) — for the quantities."""
    from . import roofplanes as RP
    from . import structure as S
    if not r.get("dorm") or r.get("cover") == "glass":
        return []
    wall_t = max((float(w["t"]) for w in doc.get("walls") or []
                  if w.get("level") == r.get("level")), default=0.20)
    base = S.roof_base(r, li)
    try:
        planes = RP.roof_planes(r, base, wall_t)
    except Exception:  # noqa: BLE001 — its slopes unread: none counted
        return []
    out = []
    for d in r["dorm"]:
        fr = frame(d, planes)
        if fr is None or not ok(fr):
            continue
        o, _h = _window(fr, d)
        out.append((d, walls_area(d, planes),
                    None if o is None else (o["w"], o["h"])))
    return out
