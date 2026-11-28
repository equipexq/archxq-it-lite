# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE THE POINT GOES: ONE choice for every drawing tool, the nearest.

His «yes», 24/11/2026 (PLANO_ALINHAMENTO_UNICO — «mend one and the next
regresses»): every tool had its own pulls, each with its own reach, asked one
after the other. Here is the one that weighs and the ONE table of reaches; a
tool only says WHAT can hold its point (``snaptool.CoreSnap``). A change here
is judged by tests/test_snap_matrix — every tool, the same scenes.

How it began: his house, 24/11/2026 (an opening round the lift, «it does not line up»):
within 10 px of the lift's corner five points pulled one after the other —
the host's, a guide, the ghost level's corners, the raw ends of the centre
lines (a lower wall drawn «Inside» ends on the next wall's FACE: not a
corner at all) — each from its own reach, the first asked winning; and a
ghost's edge 7 cm off dragged the cursor off the red / green line it was
running along, so the sides came out a few mm askew.

Here everything that can hold the point is weighed together, in pixels:

* POINTS: the corners of the walls' faces, where the centre lines MEET (a
  free end where they don't), the ghost levels' corners, the guides' points;
* LINES: the centre lines, the faces (once the wall is wide enough on the
  screen), the edge under the cursor, the ghost's edges, the guides — and
  the red / green lines through the corners placed;
* a red / green line or a guide and another line near the cursor: where
  they CROSS — along the red / green line
  the point stops where it meets a wall, it never leaves it;
* FARTHER (``FAR_PX``): a guide's crossing, a wall's end for another wall —
  when nothing else holds, or along the very line that passes through it.

The nearest wins; nothing near: None (the tool's own rules, as before).

Pure — no Qt: ``Cands`` is built by the tool from the walls; the pixels
come through ``to_px``."""
from __future__ import annotations

import math

from . import walls as W

#: px — a point holds the cursor within this (a face's corner: as over a
#: window, openingpull.CORNER_PX)
#: (a column's centre, a wall's corner for a column, a footing's point — an
#: excavation's corner: the structure's own points, as they always pulled)
POINT_PX = {"face": 6.0, "magnet": 14.0, "pit": 12.0}
POINT_FAR = 9.0
#: px — …and the points that pull from farther (his asks: the guides' own,
#: 05/10 «it takes skill to land on it»; a wall's end for another wall, 19/11)
FAR_PX = {"guide": 16.0, "joint": 16.0, "gjoint": 16.0}
#: px — RIGHT ON a corner of the level (or a guide's) it is that corner,
#: whatever line the point runs along (the host's own reach)
ON_PX = 4.0
ON_KINDS = frozenset({"joint", "centre", "guide"})
#: px — …and where two lines cross
CROSS_PX = 9.0
#: px — the reach of each kind of line
LINE_PX = {"centre": 10.0, "gcentre": 10.0, "face": 4.0, "edge": 4.0,
           "ghost": 5.0, "guide": 8.0, "axis": 6.0, "align": 4.0, "end": 4.0,
           "foot": 14.0, "pit": 12.0, "flush": 10.0}
#: px — a centre line holds over its wall and this far past its faces only
#: (zoomed out a wall is 4 px thin: 10 px off it is 40 cm off)
PAST_FACE_PX = 4.0
#: px — what is added to a distance: between two in the same place the
#: level's own wins over the ghost's, a corner over a crossing
LATE = {"ghost": 1.5, "gcentre": 1.5, "gjoint": 1.5, "cross": 0.5,
        "align": 0.25, "end": 0.25, "magnet": -5.0}
#: px — two faces flush at once: the column's centre on a wall's corner /
#: another column's centre comes first
FLUSH_LATE = 9.0
#: …and a face FLUSH comes before the point on that very face (the edge
#: under the cursor, a trim's beside it)
FLUSH_OVER = frozenset({"edge", "face"})
#: what is a ghost level's, what a centre line
GHOSTS = frozenset({"ghost", "gcentre", "gjoint"})
CENTRES = frozenset({"centre", "gcentre"})
#: the lines a crossing counts on
LEADS = frozenset({"axis", "align", "guide", "flush"})
#: px — half a wall on the screen: thinner, its faces do not compete with
#: its centre line (his ask, 2026-11-20)
FACE_MIN_PX = 4.0
#: px — …for a CENTRED wall over another (its point is on the centre line as
#: long as the wall is thinner than this — his ask, 19–20/11/2026)
FACE_MIN_CENTRED = 10.0
#: the red / green lines — of the corners placed, of the level's walls' ends
ORTHO = frozenset({"axis", "align", "end"})
#: px — two red / green lines this near are one: the first (the tool's own
#: points come first — his «S», 01/11/2026, two ends 1.2 mm apart)
SAME_PX = 0.5
#: px — a red / green line crosses another only this far from the corner it
#: comes from (nearer, the corner itself is what pulls) — and one of another
#: wall's end («end») this far from ANY corner: in a whole house some end is
#: always in line, and the point stopped 8 cm short of the corner
OWN_PX = 12.0
#: m — a corner this close to the red / green line of one already placed is
#: ON it (walls drawn 1–3 mm askew made the opening's sides askew)
SQUARE = 0.005


class Cands:
    """What can hold the point: ``points`` [(x, y, kind, owner, half)],
    ``lines`` [(p, u, lo, hi, kind, owner, half)] — u a unit vector, lo …
    hi along it; ``half``: half the wall's thickness for a face's line /
    corner (m), None for the rest."""

    def __init__(self) -> None:
        self.points: list = []
        self.lines: list = []

    def point(self, p, kind, owner=None, half=None) -> None:
        self.points.append((float(p[0]), float(p[1]), kind, owner, half))

    def side(self, a, b, kind, owner=None, half=None) -> None:
        dx, dy = float(b[0]) - float(a[0]), float(b[1]) - float(a[1])
        L = math.hypot(dx, dy)
        if L < 0.02:
            return
        self.lines.append(((float(a[0]), float(a[1])), (dx / L, dy / L),
                           0.0, L, kind, owner, half))


def _free(e, w, centres, meets, h) -> bool:
    """Whether the centre line's end ``e`` of ``w`` meets no wall."""
    if any(math.dist(e, m) <= 2.0 * h + 0.05 for m in meets):
        return False
    for o, s in centres:
        if o is w:
            continue
        f, d = s.project(e)
        if abs(d) <= float(o["t"]) / 2.0 + 0.02 \
                and -0.02 <= f * s.L <= s.L + 0.02:
            return False
    return True


def of_walls(walls: list, kind: str = "wall", joints: bool = False,
             centres: bool = True) -> Cands:
    """The level's straight walls (``kind`` "wall") or a ghost's ("ghost":
    their centre lines and corners only — its outlines come as loops).
    ``joints``: for a wall — their ends pull from farther, a ghost's centre
    line as the level's own. ``centres`` False: the faces alone."""
    from . import structure as S
    c = Cands()
    good = []
    for w in walls:
        try:
            if w.get("kind", "line") == "line" and W.why_not(w) is None:
                good.append(w)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
    ghost = kind == "ghost"
    if joints:
        mark, end = ("gcentre", "gjoint") if ghost else ("centre", "joint")
    else:
        mark = end = "ghost" if ghost else "centre"
    try:
        meets = [tuple(p[:2]) for p in S.wall_corners(good)] if centres \
            else []
    except Exception:  # noqa: BLE001 — no corners: the lines still pull
        meets = []
    segs = [(w, W.centre(w)) for w in good]
    for p in meets:
        own = min(segs, key=lambda e: abs(e[1].project(p)[1]),
                  default=None)
        c.point(p, end, own)
    for w, seg in segs if centres else ():
        h = float(w["t"]) / 2.0
        a, b = seg.at(0.0), seg.at(1.0)
        # up to the corner it makes (a wall drawn «Inside» ends short of it)
        fs = [0.0, 1.0]
        for m in meets:
            f, d = seg.project(m)
            if abs(d) <= 1e-3 and (-2 * h - 0.05 <= f * seg.L < 0.0 or 0.0 <
                                   (f - 1.0) * seg.L <= 2 * h + 0.05):
                fs.append(f)
        lo, hi = ((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                  for f in (min(fs), max(fs)))
        c.side(lo, hi, mark, (w, seg))
        for e in (a, b):
            if _free(e, w, segs, meets, h):
                c.point(e, end, (w, seg))
    if ghost:
        return c
    try:
        plans = W.plan(good)
    except Exception:  # noqa: BLE001
        plans = {}
    by_id = {w.get("id"): (w, seg) for w, seg in segs}
    seen: set = set()
    for wid, pcs in plans.items():
        if wid not in by_id:
            continue
        w, seg = by_id[wid]
        h = float(w["t"]) / 2.0

        def on_face(q) -> bool:          # (a mitre's middle is not)
            return abs(abs(seg.project(q)[1]) - h) <= 2e-3
        for pc in pcs:
            for loop in [pc.get("outer") or []] + list(pc.get("holes") or []):
                n = len(loop)
                for i in range(n):
                    a, b = loop[i], loop[(i + 1) % n]
                    k = (round(float(a[0]), 3), round(float(a[1]), 3))
                    if k not in seen and on_face(a):
                        seen.add(k)
                        c.point(a, "face", None, h)
                    if on_face(a) and on_face(b) \
                            and abs(seg.project(a)[1]
                                    - seg.project(b)[1]) < h:
                        c.side(a, b, "face", None, h)
    return c


def of_loops(loops, kind: str = "ghost", walls=()) -> Cands:
    """A ghost level's outlines: their corners and sides. ``walls``: the
    ghost's — their faces then give way to their centre lines while thin
    on the screen, as the level's own (for a centred wall)."""
    c = Cands()
    segs = []
    for w in walls or ():
        try:
            if w.get("kind", "line") == "line" and W.why_not(w) is None:
                segs.append((W.centre(w), float(w["t"]) / 2.0))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue

    def half(q):
        """Half the wall whose body ``q`` is in or on (None: no wall)."""
        for seg, h in segs:
            f, d = seg.project(q)
            if abs(d) <= h + 2e-3 and -2 * h <= f * seg.L <= seg.L + 2 * h:
                return h
        return None
    for loop in loops or ():
        n = len(loop)
        for i in range(n):
            a, b = loop[i], loop[(i + 1) % n]
            c.point(a, kind, None, half(a))
            m = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            c.side(a, b, kind, None, half(m))
    return c


def _cross(l1, l2):
    (p, u), (q, v) = l1[:2], l2[:2]
    det = u[0] * v[1] - u[1] * v[0]
    if abs(det) < 0.1:                   # (near parallel: no crossing)
        return None
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / det
    s = ((q[0] - p[0]) * u[1] - (q[1] - p[1]) * u[0]) / det
    for L, at in ((l1, t), (l2, s)):
        if not L[2] - 1e-6 <= at <= L[3] + 1e-6:
            return None
    return (p[0] + u[0] * t, p[1] + u[1] * t)


def _near_lines(here_px, raw, scale, cands, ortho,
                face_min=FACE_MIN_PX) -> list:
    """The lines whose reach the cursor is in: [(px, line, its foot)]."""
    far, big = 40.0 / scale, 1e6
    near = []
    had: list = []
    for coord, q, kind in ortho:
        v = q[0] if coord == "x" else q[1]
        if any(c == coord and abs(v - o) * scale < SAME_PX for c, o in had):
            continue
        had.append((coord, v))
        p = (q[0], raw[1]) if coord == "x" else (raw[0], q[1])
        u = (0.0, 1.0) if coord == "x" else (1.0, 0.0)
        near.append((here_px(*p), (p, u, -big, big, kind, (coord, q), None),
                     p))
    for c in cands:
        for L in c.lines:
            (x, y), (ux, uy), lo, hi, _kind, _own, half = L
            if half is not None and half * scale < face_min:
                continue
            if abs(-(raw[0] - x) * uy + (raw[1] - y) * ux) > far:
                continue
            t = (raw[0] - x) * ux + (raw[1] - y) * uy
            t = min(max(t, lo), hi)
            foot = (x + ux * t, y + uy * t)
            if math.dist(foot, raw) <= far:
                near.append((here_px(*foot), L, foot))

    def reach(L) -> float:
        px = LINE_PX.get(L[4], 4.0)
        if L[4] in CENTRES and L[5] is not None:
            px = min(px, float(L[5][0]["t"]) / 2.0 * scale + PAST_FACE_PX)
        return px
    return [n for n in near if n[0] <= reach(n[1])]


def solve(here, raw, to_px, cands: list, ortho=(), face_min=FACE_MIN_PX):
    """The point for the cursor at ``here`` (px), ``raw`` on the plan:
    → {"p", "hit": "cross" | "line" | None, "kind", "owner", "aligned":
    [(coord, corner)]} or None. ``cands``: [Cands]; ``ortho``: [(coord,
    corner, kind)] — "x": the green line x = corner's, "y": the red one;
    kind "axis" (the corner before), "align" (a corner placed) or "end"
    (another wall's: the last to be asked); ``face_min``: px — a wall's
    faces hold only from this half thickness on."""
    o = to_px(raw[0], raw[1])
    if not here or not o:
        return None
    scale = 0.0                          # px a metre, the least of the two
    for dx, dy in ((0.1, 0.0), (0.0, 0.1)):
        q = to_px(raw[0] + dx, raw[1] + dy)
        if q:
            m = math.dist(o, q) / 0.1
            scale = m if not scale else min(scale, m)
    if scale <= 0.0:
        return None
    far = 40.0 / scale

    def here_px(x, y) -> float:
        q = to_px(x, y)
        return math.dist(here, q) if q else 1e6
    near = _near_lines(here_px, raw, scale, cands, ortho, face_min)
    # running along red / green from the corner before: a point OFF that
    # line holds the cursor only when it is the nearer of the two
    axis = min((n for n in near if n[1][4] == "axis"),
               key=lambda n: n[0], default=None)

    def off_axis(x, y, d) -> bool:
        if axis is None or d <= axis[0]:
            return False
        (px, py), (ux, uy) = axis[1][:2]
        return abs(-(x - px) * uy + (y - py) * ux) * scale > 1.0
    best = None                          # (px with its lateness, result)
    farther: list = []                   # (px with its lateness, result)
    corners: list = []                   # every one around
    weak = None                          # a crossing of an «end»'s line
    on = None                            # right on a corner
    for c in cands:
        for x, y, kind, owner, half in c.points:
            if abs(x - raw[0]) > far or abs(y - raw[1]) > far \
                    or (half is not None and half * scale < face_min):
                continue
            d = here_px(x, y)
            corners.append((x, y))
            got = (d + LATE.get(kind, 0.0),
                   {"p": (x, y), "hit": "cross", "kind": kind,
                    "owner": owner, "aligned": []})
            if d <= ON_PX and kind in ON_KINDS \
                    and (on is None or got[0] < on[0] - 1e-9):
                on = got
            if off_axis(x, y, d + min(LATE.get(kind, 0.0), 0.0)):
                continue
            if d <= POINT_PX.get(kind, POINT_FAR):
                if best is None or got[0] < best[0] - 1e-9:
                    best = got
            elif d <= FAR_PX.get(kind, 0.0):
                farther.append(got)

    def aligned(*ls):
        return [L[5] for L in ls if L[4] in ORTHO]
    for i, (_da, a, _fa) in enumerate(near):
        for _db, b, _fb in near[i + 1:]:
            # two walls' own lines: their corners are points already (a
            # centre line through the next wall's face is no corner)
            end = "end" in (a[4], b[4])
            q = _cross(a, b) if end or {a[4], b[4]} & LEADS else None
            if q is None:
                continue
            if "flush" in (a[4], b[4]) and (
                    {a[4], b[4]} & (FLUSH_OVER | GHOSTS)):
                continue
            d = here_px(*q)
            if d > CROSS_PX or off_axis(q[0], q[1], d):
                continue
            if any(x[4] in ("align", "end")
                   and math.dist(q, x[5][1][:2]) * scale < OWN_PX
                   for x in (a, b)):
                continue
            if end and any(math.dist(q, k) * scale < OWN_PX
                           for k in corners):
                continue
            d += LATE["cross"] + max(LATE.get(a[4], 0.0),
                                     LATE.get(b[4], 0.0))
            if "flush" in (a[4], b[4]):
                d += FLUSH_LATE
            old = weak if end else best
            if old is None or d < old[0] - 1e-9:
                wall = next((x for x in (a, b) if x[4] in CENTRES), None)
                kinds = {a[4], b[4]}
                got = (d, {"p": q, "hit": "cross",
                           "kind": wall[4] if wall else
                           "ghost" if "ghost" in kinds else "cross",
                           "owner": wall[5] if wall else None,
                           "aligned": aligned(a, b)})
                if end:
                    weak = got
                else:
                    best = got
    if on is not None and (best is None or best[1]["kind"] == "cross"
                           or best[1]["aligned"] or on[0] <= best[0]):
        return on[1]                     # (another corner nearer: that one)
    if best is not None:
        return best[1]
    held = [n for n in near if n[1][4] != "end"]
    if not held and farther:
        return min(farther, key=lambda n: n[0])[1]
    if not near:
        return None
    flush = any(n[1][4] == "flush" for n in near)
    _d, L, foot = min(held or near, key=lambda n: n[0] + (
        FLUSH_LATE + 1.0 if flush and n[1][4] in FLUSH_OVER
        else LATE.get(n[1][4], 0.0)))
    (px, py), (ux, uy) = L[:2]
    along = [n for n in farther if abs(
        -(n[1]["p"][0] - px) * uy + (n[1]["p"][1] - py) * ux)
        <= max(1e-3, 1.0 / scale)]
    if along:                            # the held line passes through it
        return min(along, key=lambda n: n[0])[1]
    if weak is not None:
        return weak[1]
    return {"p": foot, "hit": None if L[4] in ORTHO else "line",
            "kind": L[4], "owner": L[5] if L[4] in CENTRES else None,
            "aligned": aligned(L)}


def squared(p, placed: list) -> list:
    """``p`` exactly in line with a corner already placed, when it is only
    a hair off (``SQUARE``) — the nearest one for each way."""
    out = [float(p[0]), float(p[1])]
    for i in (0, 1):
        got = min((abs(float(q[i]) - out[i]), float(q[i]))
                  for q in placed) if placed else (1.0, 0.0)
        if got[0] <= SQUARE:
            out[i] = got[1]
    return [round(out[0], 4), round(out[1], 4)]
