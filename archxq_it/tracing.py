# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Walls traced over a DXF (0.15.0, PLANO_0150.md B8 — his note,
2026-10-05: tracing over a DWG, which side of an open run is the inside
looked random). A plan draws a wall as TWO parallel lines; the band
between them is a «lane». With a DXF under the level, the wall tool finds
the lanes 5–60 cm wide: pointed inside one, the point goes to its MIDDLE
(at a corner, where two lanes' middles cross) and the wall takes the lane's
width, centred — so it lies exactly between the drawing's lines, whichever
way it is drawn.

A wall drawn with its LAYERS is more than two lines (a 4 · 14 · 4 cm one:
four): the lines inside it are no wall's — ``layer_lines`` finds them and
they are left out, here and in «Make» (importdxf), so the wall is the whole
of it (25/11/2026: over a plan of ours the tool took 14 or 18 cm, off the
middle, for a 22 cm wall; «Make» raised a 14 cm wall in every 22 cm one).

At a CORNER with a window or a door by it (25/11/2026, his test: two walls
of his house he could not line up), the wall between the corner and the
opening is too short to be a lane: the other wall's lane, carried on across
the opening, makes the corner (``_corner_across``); and a crossing wall's
end with a window's jamb, a wider «lane» across the corner, no longer
takes the point off the middles (the narrowest lane first).
Pure (no Qt).
"""
from __future__ import annotations

import bisect
import math

LO, HI = 0.05, 0.60         # m: how wide a wall drawn as two lines may be
PARALLEL = math.radians(1.0)
MIN_OVERLAP = 0.20          # m: the two lines run side by side at least this
SAME = 0.003                # m: closer than this, one line drawn twice
THIN = 0.009                # m: a finish is at least this (less: a trim's, a
#                             sill's line by the wall's face)
APART = 0.25                # m: two walls back to back, each up to this thick
COVER = 0.5                 # …a line running along so much of another
PIER = 0.3                  # …and of a pier's (its faces, mitred, are short)
BESIDE = 6.0                # m: across a door or a window, the same wall
MOST = 0.8                  # of a layer's line, all along, has its finish
PLENTY = 4.0                # m: a finish so thick, in the whole drawing
SYMBOL = 0.07               # m: a «lane» narrower: a door's or a window's
#                             symbol (weighed last)
MANY = 20000                # lines: a drawing with more is read as it is


def _unit(dx, dy):
    L = math.hypot(dx, dy)
    return (dx / L, dy / L) if L > 1e-12 else (0.0, 0.0)


def layer_lines(segs) -> set:
    """The indexes of the lines drawn INSIDE a wall: where its layers meet.
    Such a line has, on one side, another less than LO away (no wall, no
    room between them: a finish), and on the other the rest of the wall,
    LO … HI away — and nearly all along it, not only by a window (a sill
    out of the wall) or at a leaf standing open; a finish as thick, in the
    whole drawing, PLENTY long. Not two walls back to back (a joint between
    them): there another face is beyond, up to APART away. When in doubt:
    not one. Lines of one drawing layer (a PDF's pen) only are looked at
    together."""
    if len(segs) > MANY:
        return set()
    groups: dict = {}
    for k, q in enumerate(segs):
        x0, y0, x1, y1 = (float(v) for v in q[:4])
        if math.hypot(x1 - x0, y1 - y0) < LO:
            continue
        ang = math.atan2(y1 - y0, x1 - x0) % math.pi
        key = int(round(math.degrees(ang) / 0.05)) % 3600
        groups.setdefault((q[4] if len(q) > 4 else None, key),
                          []).append((k, x0, y0, x1, y1))
    got = [q for items in groups.values() for q in _inner(items)]
    return {k for k, t, _L in got
            if sum(L for _k, t2, L in got if abs(t2 - t) <= SAME) >= PLENTY}


def _inner(items) -> list:
    """``layer_lines`` of one direction's lines ([(index, x0, y0, x1, y1)]),
    the whole drawing not asked: [(index, its finish's thickness, length)]."""
    # (along the group's own way: its longest line's)
    _k, x0, y0, x1, y1 = max(
        items, key=lambda i: math.hypot(i[3] - i[1], i[4] - i[2]))
    u = _unit(x1 - x0, y1 - y0)
    n = (-u[1], u[0])
    row = []
    for k, x0, y0, x1, y1 in items:
        off = ((x0 + x1) * n[0] + (y0 + y1) * n[1]) / 2
        a, b = sorted((x0 * u[0] + y0 * u[1], x1 * u[0] + y1 * u[1]))
        row.append((off, a, b, k))
    row.sort()
    offs = [r[0] for r in row]

    def along(off, a, b, cover: float = COVER) -> list:
        """How far off are the lines that run along a … b (signed)."""
        i = bisect.bisect_left(offs, off - HI - SAME)
        j = bisect.bisect_right(offs, off + HI + SAME)
        near = [(row[m][0] - off, max(row[m][1], a), min(row[m][2], b))
                for m in range(i, j)
                if min(row[m][2], b) > max(row[m][1], a)]
        out, m = [], 0
        while m < len(near):                  # (pieces of one line together)
            e = m
            while e < len(near) and near[e][0] - near[m][0] <= SAME:
                e += 1
            got, end = 0.0, a
            for _d, lo, hi in sorted(near[m:e], key=lambda t: t[1]):
                got += max(0.0, hi - max(lo, end))
                end = max(end, hi)
            if got >= cover * (b - a):
                out.append(sum(t[0] for t in near[m:e]) / (e - m))
            m = e
        return out

    def last(ds, d) -> float:
        """The far side of the thin layers from ``d`` on."""
        for x in ds:
            if x > d:
                if x - d >= LO - 1e-4:
                    break
                d = x
        return d

    found = []                                # (off, a, b, its face, index)
    for off, a, b, k in row:
        ds = along(off, a, b)
        for way in (1, -1):
            finish = sorted(d * way for d in ds if d * way > THIN)
            inside = sorted(-d * way for d in ds if -d * way > THIN)
            if not finish or finish[0] >= LO - 1e-4:
                continue                      # no thin layer on this side
            face = last(finish, finish[0])    # the wall's face
            core = next((d for d in inside if d >= LO - 1e-4), None)
            if core is None or core + face > HI + 1e-4 \
                    or b - a < core + face:
                continue                      # (or a jamb's own lines)
            beyond = next((d - face for d in finish if d > face + SAME),
                          None)
            if beyond is not None and (beyond <= APART
                                       or beyond <= core + SAME):
                continue                      # another wall, back to back
            end = last(inside, core)
            if any(end + SAME < d <= end + APART for d in inside):
                continue                      # (a wall's face there: what is
                #                               between is a room)
            found.append((off, a, b, way * face, k))
            break

    def in_line(off, a, b, off2, a2, b2) -> bool:
        return abs(off - off2) <= SAME and max(a - b2, a2 - b) <= BESIDE

    def finished(off, a, b, face) -> bool:
        return any(abs(d - face) <= SAME for d in along(off, a, b, PIER))

    drop = set()
    for off, a, b, face, k in found:
        # its line, all along: with its finish — but by a window only: the
        # face of a wall
        yes = no = 0.0
        for off2, a2, b2, _k2 in row:
            if in_line(off2, a2, b2, off, a, b):
                if finished(off2, a2, b2, face):
                    yes += b2 - a2
                else:
                    no += b2 - a2
        if yes >= MOST * (yes + no):
            drop.add(k)
    sure = [f for f in found if f[4] in drop]
    # a pier between two windows, a wall's short end at a corner: in line
    # with a layer found, its finish on the same side
    for off, a, b, k in row:
        if k not in drop and any(
                in_line(off, a, b, f[0], f[1], f[2])
                and finished(off, a, b, f[3]) for f in sure):
            drop.add(k)
            sure.append((off, a, b, next(
                f[3] for f in sure if in_line(off, a, b, f[0], f[1], f[2])
                and finished(off, a, b, f[3])), k))
    return [(f[4], abs(f[3]), f[2] - f[1]) for f in sure]


def one_layer(segs) -> bool:
    """The lines are all of one layer of the drawing."""
    return len({q[4] for q in segs if len(q) > 4}) <= 1


def lanes(segs, lo: float = LO, hi: float = HI, walls: bool = False) -> list:
    """[{"a", "b" (its middle line), "w" (its width), "u" (its way)}] —
    every two drawing lines parallel, ``lo``…``hi`` apart, side by side.
    ``segs``: [(x0, y0, x1, y1), …]. A wall's layers are no lanes — told
    from the walls' own lines (``walls``: the segs are those; or they are
    of one layer); a whole drawing, its hatches and symbols in it: as it
    is."""
    items = []
    inner = layer_lines(segs) if walls or one_layer(segs) else set()
    lines = []                  # (a window's sill, its glass: _opening)
    for k, s in enumerate(segs):
        if k in inner:
            continue
        x0, y0, x1, y1 = (float(v) for v in s[:4])
        L = math.hypot(x1 - x0, y1 - y0)
        if L >= LO:
            lines.append((x0, y0, x1, y1))
        if L < MIN_OVERLAP:
            continue
        u = _unit(x1 - x0, y1 - y0)
        if u[0] < -1e-12 or (abs(u[0]) <= 1e-12 and u[1] < 0):
            u = (-u[0], -u[1])                    # one way per direction
        ang = math.atan2(u[1], u[0])
        if ang < -math.pi / 2 + PARALLEL:         # (near-vertical: one side)
            u = (-u[0], -u[1])
            ang = math.atan2(u[1], u[0])
        items.append((ang, (x0, y0), (x1, y1), u, L))
    items.sort(key=lambda it: it[0])
    out = []
    n = len(items)
    for i in range(n):
        ai, p0, p1, u, _L = items[i]
        nx, ny = -u[1], u[0]
        for j in range(i + 1, n):
            aj, q0, q1, _v, _M = items[j]
            if aj - ai > PARALLEL:
                break
            # across: q0's distance from p's line
            d = (q0[0] - p0[0]) * nx + (q0[1] - p0[1]) * ny
            if not lo - 1e-9 <= abs(d) <= hi + 1e-9:
                continue
            # along: where the two overlap
            s = sorted(((p0[0] - p0[0]) * u[0] + (p0[1] - p0[1]) * u[1],
                        (p1[0] - p0[0]) * u[0] + (p1[1] - p0[1]) * u[1]))
            t = sorted(((q0[0] - p0[0]) * u[0] + (q0[1] - p0[1]) * u[1],
                        (q1[0] - p0[0]) * u[0] + (q1[1] - p0[1]) * u[1]))
            a, b = max(s[0], t[0]), min(s[1], t[1])
            if b - a < MIN_OVERLAP:
                continue
            mx, my = p0[0] + nx * d / 2, p0[1] + ny * d / 2
            out.append({"a": (mx + u[0] * a, my + u[1] * a),
                        "b": (mx + u[0] * b, my + u[1] * b),
                        "w": round(abs(d), 4), "u": u})
    # the narrowest first: a wall's two faces, not a face and the next wall
    out.sort(key=lambda la: la["w"])
    return Lanes(out, lines)


class Lanes(list):
    """``lanes``' list — and the drawing's ``lines`` they come from."""

    def __init__(self, items=(), lines=()) -> None:
        super().__init__(items)
        self.lines = list(lines)
        self.seen: dict = {}            # (_opening's answers, kept)


def _inside(la, p, slack: float) -> float | None:
    """How far p is off the lane's middle — None: not in it."""
    (ax, ay), u = la["a"], la["u"]
    L = math.dist(la["a"], la["b"])
    s = (p[0] - ax) * u[0] + (p[1] - ay) * u[1]
    if not -la["w"] - slack <= s <= L + la["w"] + slack:
        return None
    off = abs((p[0] - ax) * -u[1] + (p[1] - ay) * u[0])
    return off if off <= la["w"] / 2 + slack else None


def _holds(wide, la) -> bool:
    """The lane ``wide`` has ``la`` inside it, across."""
    u = wide["u"]
    if abs(u[0] * la["u"][1] - u[1] * la["u"][0]) > math.sin(PARALLEL):
        return False
    mx, my = ((la["a"][0] + la["b"][0]) / 2, (la["a"][1] + la["b"][1]) / 2)
    off = abs((mx - wide["a"][0]) * -u[1] + (my - wide["a"][1]) * u[0])
    return off + la["w"] / 2 <= wide["w"] / 2 + 0.005


def snap(ls: list, p, slack: float = 0.02, t: float | None = None):
    """(the point on the lanes' middle, the lane) — at a corner, where the
    middles of the two lanes there cross; None: p is in no lane. ``t``: how
    thick the wall being drawn is — of the lanes one inside another there
    (a wall with thick layers: brick, insulation, block), the one as wide
    as it."""
    here = []
    for la in ls:
        off = _inside(la, p, slack)
        if off is not None:
            here.append((off, la))
    if not here:
        return None
    # the narrowest first (a wall's two faces), then the nearest: at a
    # corner, a crossing wall's end and a window's jamb make a WIDER
    # «lane» across it, its middle off the wall's
    here.sort(key=lambda h: (h[1]["w"] < SYMBOL, round(h[1]["w"], 3), h[0]))

    def whole(la):
        return next((x for _o, x in here if t and abs(x["w"] - t) <= 0.006
                     and _holds(x, la)), la)
    best = whole(here[0][1])
    for _off, other in here[1:]:
        cr = best["u"][0] * other["u"][1] - best["u"][1] * other["u"][0]
        if abs(cr) < math.sin(math.radians(10)):
            continue                              # (side by side)
        other = whole(other)
        a, u, b, v = best["a"], best["u"], other["a"], other["u"]
        t = ((b[0] - a[0]) * v[1] - (b[1] - a[1]) * v[0]) / cr
        x = (a[0] + u[0] * t, a[1] + u[1] * t)
        if math.dist(x, p) <= max(best["w"], other["w"]) + slack:
            return [round(x[0], 4), round(x[1], 4)], best
    for _off, la in here:                 # (the narrowest first)
        x = _corner_across(ls, la, p, slack)
        if x is not None:
            return [round(x[0], 4), round(x[1], 4)], best
    (ax, ay), u = best["a"], best["u"]
    s = (p[0] - ax) * u[0] + (p[1] - ay) * u[1]
    return [round(ax + u[0] * s, 4), round(ay + u[1] * s, 4)], best


def _corner_across(ls: list, best, p, slack: float):
    """At an END of the lane ``best``, the corner with a wall whose lane
    stops short of it — a window or a door by the corner: the piece of wall
    between them too short to be a lane. Its middle carried on (up to
    BESIDE) crosses ``best``'s there — None: no such wall."""
    a, u = best["a"], best["u"]
    L = math.dist(best["a"], best["b"])
    s0 = (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]
    reach = best["w"] + slack
    if best["w"] < SYMBOL or reach < s0 < L - reach:
        return None                      # (along it: no corner here)
    got = None
    for la in ls:
        v = la["u"]
        cr = u[0] * v[1] - u[1] * v[0]
        if abs(cr) < math.sin(math.radians(80)):
            continue                      # (square corners only)
        b = la["a"]
        t = ((b[0] - a[0]) * v[1] - (b[1] - a[1]) * v[0]) / cr
        x = (a[0] + u[0] * t, a[1] + u[1] * t)
        d = math.dist(x, p)
        if d > max(best["w"], la["w"]) + slack:
            continue
        # x beyond la's end, by no more than BESIDE (and not in it: the
        # lanes in which p is were weighed already)
        sv = (x[0] - b[0]) * v[0] + (x[1] - b[1]) * v[1]
        Lv = math.dist(la["a"], la["b"])
        out = -sv if sv < 0 else sv - Lv
        if not la["w"] / 2 < out <= BESIDE:
            continue
        if abs(la["w"] - best["w"]) > 0.006:
            continue                      # (a wall as thick: its corner)
        if not _opening(ls, la, sv, Lv):
            continue                      # (a room crossed: no corner)
        if got is None or d < got[0]:
            got = (d, x)
    return got[1] if got else None


def _opening(ls, la, sv: float, Lv: float) -> bool:
    """The wall of the lane ``la`` carries on from its end to ``sv`` (along
    it) as an OPENING: lines run inside its band (a window's sill, its
    glass, its frame) over half that stretch at least — not a room crossed
    to a wall in line far off. Only the lanes from ``lanes`` know their
    drawing's lines (else: no)."""
    lines = getattr(ls, "lines", None)
    if lines is None:
        return False
    lo, hi = (sv, 0.0) if sv < 0 else (Lv, sv)
    if hi - lo <= la["w"] + 0.05:
        return True                       # (a few cm: the corner itself)
    key = (id(la), round(lo, 2), round(hi, 2))
    if key in ls.seen:
        return ls.seen[key]
    a, u = la["a"], la["u"]
    half = la["w"] / 2 + 0.005
    got = []
    for x0, y0, x1, y1 in lines:
        d0 = (x0 - a[0]) * -u[1] + (y0 - a[1]) * u[0]
        d1 = (x1 - a[0]) * -u[1] + (y1 - a[1]) * u[0]
        if abs(d0) > half or abs(d1) > half:
            continue                      # (not inside its band)
        s1 = (x0 - a[0]) * u[0] + (y0 - a[1]) * u[1]
        s2 = (x1 - a[0]) * u[0] + (y1 - a[1]) * u[1]
        if abs(d1 - d0) > 0.2 * abs(s2 - s1):
            continue                      # (across it: a jamb, a leaf)
        s1, s2 = max(min(s1, s2), lo), min(max(s1, s2), hi)
        if s2 > s1:
            got.append((s1, s2))
    cover, end = 0.0, lo
    for s1, s2 in sorted(got):
        cover += max(0.0, s2 - max(s1, end))
        end = max(end, s2)
    ls.seen[key] = ok = cover >= 0.5 * (hi - lo)
    return ok

