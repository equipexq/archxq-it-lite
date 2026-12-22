# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The host's own Move / Rotate / Copy on ArchXQ's elements — adopted.

IngeTrazo's Move (M), Ctrl+Move (copy), its arrays (x3, /3) and Rotate (Q)
shift a group's vertices in place, in the same order, and a copy keeps the
group's ``ext`` — ArchXQ's tag. So every element built carries, in its
tag, where three of its vertices were (``ref``); after any host command
the groups whose vertices are no longer there were moved, turned or copied
by the user. Their rigid motion (a turn about Z + a shift) is read from
those three points and applied to the element's RECORD — the record stays
the source of truth: the rebuild puts the element where the user left it,
with its slab openings, materials, stacking, joins (his ask, 2026-10-08:
«never below what IngeTrazo already does»).

The host's Scale (S) works the same way (his rule, 2026-10-08: the basic
tools work EXACTLY as IngeTrazo's): a column, a footing, a beam, a drawn
slab take the sizes their group was stretched to (``reshaped``). What a
record can't hold (stretched askew, tilted, mirrored, a ramp or a stair
stretched — that's its steps: its window) goes back where it was, and
the user is told to use its window. Pure data — no Qt; ui.py hooks it.
"""
from __future__ import annotations

import copy
import math

from . import model

#: the record kinds a host Move / Rotate / Copy is adopted for — a wall
#: moved stretches the walls joined to it (wallmove.py, 2026-10-10)
ADOPT = ("column", "beam", "footing", "slab", "roof", "ramp", "stair",
         "wall", "guard", "glazing", "shaped", "panel")
#: what hangs on walls / openings (a baseboard on a wall's face, a curtain
#: on a window): never moved by itself — it follows them at the rebuild —
#: but COPIED with them: a copy of a room keeps its baseboards and curtains,
#: on the copied walls (his cabin, 19/12/2026)
#: (a feature ceiling: in its room, found again by its seed — copied, it
#: goes with the copy, into the room there; moved alone it stays; 20/12)
FOLLOW = ("profile", "drapery", "fceiling")
TOL = 0.002                     # m — a vertex «still there»


def _p(v) -> tuple:
    q = v.position
    return (q.x(), q.y(), q.z())


def stamp(group, k: int = 0) -> None:
    """Where three of the group's vertices are now (its first one, the one
    farthest from it in plan, the one farthest in height) — in its tag,
    so a copy carries it too. ``k``: which group of its element it is."""
    from .compat import EXT_KEY
    vs = group.mesh.vertices
    if not vs:
        return
    p0 = _p(vs[0])
    i1 = max(range(len(vs)), key=lambda i: math.hypot(_p(vs[i])[0] - p0[0],
                                                       _p(vs[i])[1] - p0[1]))
    i2 = max(range(len(vs)), key=lambda i: abs(_p(vs[i])[2] - p0[2]))
    ext = dict(group.ext or {})
    rec = dict(ext.get(EXT_KEY) or {})
    rec["ref"] = [[i, *(round(c, 5) for c in _p(vs[i]))]
                  for i in (0, i1, i2)]
    zs = [_p(v)[2] for v in vs]
    rec["zr"] = [round(min(zs), 5), round(max(zs), 5)]   # (Scale: heights)
    rec["k"] = k
    ext[EXT_KEY] = rec
    group.ext = ext


def motion(group):
    """None = where it was built; else ``(theta_deg, (tx, ty), dz)`` — the
    turn about Z (about the origin) and shift that took it from there; or
    "bad" for a motion a record can't hold (scaled, tilted, mirrored)."""
    from .compat import _rec
    ref = _rec(group).get("ref")
    if not ref:
        return None
    ext = getattr(group, "ext", None)
    if isinstance(ext, dict) and "live_cut" in ext:
        # a live boolean of the host on it (livecut.py): it moves by its
        # matrix alone — its mesh (the cut) is never read for this
        from .livecut import where
        now = where(group, [tuple(r[1:]) for r in ref])
    else:
        vs = group.mesh.vertices
        if any(r[0] >= len(vs) for r in ref):
            return None
        xf = getattr(group, "xform", None)
        if xf is None:
            now = [_p(vs[r[0]]) for r in ref]
        else:
            # a copy PASTED (Ctrl+C, Ctrl+V): the host stamps it as its
            # mesh — where it was copied from — plus a matrix. Read by the
            # mesh alone it was «still there»: never made ArchXQ's, and the
            # next change of the original swept it away (his cabin, 19/12)
            now = []
            for r in ref:
                q = xf.map(vs[r[0]].position)
                now.append((q.x(), q.y(), q.z()))
    was = [tuple(r[1:]) for r in ref]
    if all(math.dist(a, b) < TOL for a, b in zip(was, now)):
        return None
    # rigid: every distance kept, and every point rose / sank the same
    for i in range(3):
        for j in range(i + 1, 3):
            if abs(math.dist(was[i], was[j]) - math.dist(now[i], now[j])) \
                    > TOL:
                return "bad"
    dzs = [b[2] - a[2] for a, b in zip(was, now)]
    if max(dzs) - min(dzs) > TOL:
        return "bad"                                    # tilted
    # the turn, from the pair farthest apart in plan
    (a0, a1), (b0, b1) = (was[0], was[1]), (now[0], now[1])
    if math.hypot(a1[0] - a0[0], a1[1] - a0[1]) > 0.01:
        th = math.atan2(b1[1] - b0[1], b1[0] - b0[0]) \
            - math.atan2(a1[1] - a0[1], a1[0] - a0[0])
        # a mirror keeps the distances but flips the turn of the third point
        if _side(was) * _side(now) < -1e-6:
            return "bad"
    else:
        th = 0.0
    c, s = math.cos(th), math.sin(th)
    tx = b0[0] - (c * a0[0] - s * a0[1])
    ty = b0[1] - (s * a0[0] + c * a0[1])
    return (math.degrees(th), (tx, ty), sum(dzs) / 3)


def _same(m1, m2) -> bool:
    return abs(_angle(m1[0] - m2[0])) < 0.01 and \
        math.dist(m1[1], m2[1]) < TOL


def _side(ps) -> float:
    (x0, y0, _), (x1, y1, _), (x2, y2, _) = ps
    return (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)


def _angle(a: float) -> float:
    """−180 < a ≤ 180, rounded."""
    a = (a + 180.0) % 360.0 - 180.0
    return round(180.0 if abs(a + 180.0) < 1e-9 else a, 3)


def moved(rec: dict, m) -> dict:
    """The record taken by the motion ``m`` (see ``motion``) — its points
    turned and shifted, its angle turned. (The height stays: a level's
    elements stay on it — but a piece adopted as it is, whose height is
    its own: it goes up / down too.)"""
    th, (tx, ty), _dz = m
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))

    def pt(p):
        return [round(c * p[0] - s * p[1] + tx, 4),
                round(s * p[0] + c * p[1] + ty, 4)]
    r = copy.deepcopy(rec)
    if "x" in r and "y" in r:
        r["x"], r["y"] = pt((r["x"], r["y"]))
    for key in ("a", "b", "m"):
        if key in r:
            r[key] = pt(r[key])
    if "corners" in r:
        r["corners"] = [pt(p) for p in r["corners"]]
    if "seed" in r:                      # a feature ceiling's room…
        r["seed"] = pt(r["seed"])
    if r.get("rings"):                   # …and its outline last found
        r["rings"] = [[pt(p) for p in ring] for ring in r["rings"]]
    if r.get("last"):                    # a face profile's path last found
        r["last"] = [[[pt(p) for p in pts], c, s]
                     for pts, c, s in r["last"]]
    if "holes" in r:
        r["holes"] = [[pt(p) for p in h] for h in r["holes"]]
    if "pts" in r and r.get("shape") != "poly":   # a low wall's line (a
        r["pts"] = [pt(p) for p in r["pts"]]  # «poly» column's / pad's
        # corners are its own — off x, y, before the angle: they go with it)
    if r.get("path"):                    # a profile's own path, in 3D
        r["path"] = [pt(p) + [p[2]] for p in r["path"]]
    if r.get("frame"):                   # … and how its outline stands on it
        r["frame"] = [[round(c * a[0] - s * a[1], 6),
                       round(s * a[0] + c * a[1], 6), a[2]]
                      for a in r["frame"]]
    if "angle" in r:
        r["angle"] = _angle(float(r["angle"]) + th)
    if r.get("type") == "profile" and abs(_dz) > 1e-6:
        # a profile rises / sinks with the Move tool (16/11, his ask)
        from .along import moved_up
        r = moved_up(r, _dz)
    if r.get("type") in ("shaped", "panel") and not r.get("on") \
            and abs(_dz) > 1e-6:
        # a piece adopted as it is (shaped.py) rises / sinks too: its
        # height is its own, not a level's rule
        r["z"] = round(float(r.get("z", 0.0)) + _dz, 4)
    if r.get("ctrl") or r.get("hole_curves"):   # a slab with arcs: its
        from . import curved             # clicked corners go too, the fine
        r = curved.transformed(r, pt, before=rec)    # ones remade
    return r


# ---- Scale ---------------------------------------------------------------------------
#: the kinds whose sizes the host's Scale can change
RESHAPE = ("column", "footing", "beam", "slab")


def _frame(pts, ang: float):
    """The extents of plan points ``pts`` along the axes turned ``ang``
    radians: (u0, u1, v0, v1)."""
    c, s = math.cos(ang), math.sin(ang)
    us = [x * c + y * s for x, y in pts]
    vs = [-x * s + y * c for x, y in pts]
    return min(us), max(us), min(vs), max(vs)


def _box_ok(pts, ang: float, ext) -> bool:
    """Every plan point on a corner of that box: still a rectangle along
    those axes (a turned column stretched along the world's axes is not)."""
    c, s = math.cos(ang), math.sin(ang)
    u0, u1, v0, v1 = ext
    for x, y in pts:
        u, v = x * c + y * s, -x * s + y * c
        if min(abs(u - u0), abs(u - u1)) > TOL or \
                min(abs(v - v0), abs(v - v1)) > TOL:
            return False
    return True


def _unframe(u: float, v: float, ang: float):
    c, s = math.cos(ang), math.sin(ang)
    return (u * c - v * s, u * s + v * c)


def reshaped(rec: dict, group, doc: dict):
    """The record with the sizes the host's Scale gave its group — the
    same element, wider / taller / longer; None = a shape a record can't
    hold (stretched askew, a square pad made oblong…)."""
    from . import structure as S
    from .compat import _rec
    t = rec.get("type")
    if t not in RESHAPE or rec.get("auto"):
        return None
    pts3 = [_p(v) for v in group.mesh.vertices]
    if not pts3:
        return None
    plan = [(p[0], p[1]) for p in pts3]
    z0n, z1n = min(p[2] for p in pts3), max(p[2] for p in pts3)
    zr = _rec(group).get("zr") or [z0n, z1n]
    lo_moved, hi_moved = abs(z0n - zr[0]) > TOL, abs(z1n - zr[1]) > TOL
    # the vertical factor: the 1 mm kept off the faces grew with it
    fz = (z1n - z0n) / (zr[1] - zr[0]) if zr[1] - zr[0] > 1e-6 else 1.0
    r = copy.deepcopy(rec)
    sh = S.FIT_SHRINK if rec.get("fit") else S.SHRINK

    def size(old: float, was: float, now: float) -> float:
        """The new size: the old one times the stretch (the drawn one is
        ``was`` — a few mm short of the size —, now ``now``)."""
        return round(old * now / was, 4) if was > 1e-6 else old
    if t == "column" and S.is_poly(rec):
        # its own outline (C1, 12/11/2026): stretched along ITS axes —
        # each corner as far, times the stretch, from the box's middle
        ang = math.radians(float(rec.get("angle", 0.0)))
        ext = _frame(plan, ang)
        was = _frame(S.column_outline(rec, sh), ang)
        if was[1] - was[0] < 1e-6 or was[3] - was[2] < 1e-6:
            return None
        sx = (ext[1] - ext[0]) / (was[1] - was[0])
        sy = (ext[3] - ext[2]) / (was[3] - was[2])
        om = ((was[0] + was[1]) / 2, (was[2] + was[3]) / 2)
        nm = ((ext[0] + ext[1]) / 2, (ext[2] + ext[3]) / 2)

        def moved(p):
            c, s = math.cos(ang), math.sin(ang)
            u, v = p[0] * c + p[1] * s, -p[0] * s + p[1] * c
            return _unframe(nm[0] + (u - om[0]) * sx,
                            nm[1] + (v - om[1]) * sy, ang)
        drawn = [moved(p) for p in S.column_outline(rec, sh)]
        if any(min(math.dist(q, d) for d in drawn) > TOL for q in plan):
            return None                         # stretched askew
        cv = S.poly_curves(rec)
        if cv:                                  # its curves stretched too
            from . import sectionshape as SS
            got = SS.scaled({"ctrl": rec["pts"], "curves": cv}, sx, sy)
            if got is None:
                return None
            cv = got["curves"]
            if sx * sy < 0:                     # (a mirror: in the old order)
                cv = SS.reversed_shape(got["ctrl"], cv)[1]
        r = S.poly_record(r, [moved(p) for p in S.poly_ctrl_world(rec)],
                          curves=cv)
        if lo_moved or hi_moved:
            from . import model
            z0 = S.levels_info(doc, model.elevations)[rec["level"]]["z0"]
            if hi_moved:
                r["height"] = round(z1n + S.SHRINK * fz - z0, 4)
            if lo_moved:
                r["base"] = round(z0n - S.SHRINK * fz - z0, 4)
        return r
    if t == "column":
        if rec.get("shape") == "round":
            ext = _frame(plan, 0.0)
            if abs((ext[1] - ext[0]) - (ext[3] - ext[2])) > TOL:
                return None                   # a round column made oval
            r["w"] = size(float(rec["w"]), float(rec["w"]) - 2 * sh,
                          ext[1] - ext[0])
            r["x"] = round((ext[0] + ext[1]) / 2, 4)
            r["y"] = round((ext[2] + ext[3]) / 2, 4)
        else:
            ang = math.radians(float(rec.get("angle", 0.0)))
            ext = _frame(plan, ang)
            if not _box_ok(plan, ang, ext):
                return None
            r["w"] = size(float(rec["w"]), float(rec["w"]) - 2 * sh,
                          ext[1] - ext[0])
            r["d"] = size(float(rec["d"]), float(rec["d"]) - 2 * sh,
                          ext[3] - ext[2])
            # the insertion point follows: the axis lands where it is now
            mid = _unframe((ext[0] + ext[1]) / 2, (ext[2] + ext[3]) / 2, ang)
            cx, cy = S.column_centre(r)
            r["x"] = round(float(r["x"]) + mid[0] - cx, 4)
            r["y"] = round(float(r["y"]) + mid[1] - cy, 4)
        if lo_moved or hi_moved:
            from . import model
            z0 = S.levels_info(doc, model.elevations)[rec["level"]]["z0"]
            if hi_moved:
                r["height"] = round(z1n + S.SHRINK * fz - z0, 4)
            if lo_moved:
                r["base"] = round(z0n - S.SHRINK * fz - z0, 4)
        return r
    if t == "footing":
        if lo_moved or hi_moved:
            r["d"] = size(float(rec["d"]), zr[1] - zr[0], z1n - z0n)
        if rec.get("kind") == "pad" and S.is_poly(rec):
            # its own outline (C1): along its axes, as a column's
            ang = math.radians(float(rec.get("angle", 0.0)))
            ext = _frame(plan, ang)
            old = S.pad_outline(rec)
            was = _frame(old, ang)
            if was[1] - was[0] < 1e-6 or was[3] - was[2] < 1e-6:
                return None
            sx = (ext[1] - ext[0]) / (was[1] - was[0])
            sy = (ext[3] - ext[2]) / (was[3] - was[2])
            om = ((was[0] + was[1]) / 2, (was[2] + was[3]) / 2)
            nm = ((ext[0] + ext[1]) / 2, (ext[2] + ext[3]) / 2)
            c_, s_ = math.cos(ang), math.sin(ang)

            def moved(p):
                return _unframe(nm[0] + (p[0] * c_ + p[1] * s_ - om[0]) * sx,
                                nm[1] + (-p[0] * s_ + p[1] * c_ - om[1]) * sy,
                                ang)
            new = [moved(p) for p in old]
            if any(min(math.dist(q, d) for d in new) > TOL for q in plan):
                return None                     # stretched askew
            cv = S.poly_curves(rec)
            if cv:                              # its curves stretched too
                from . import sectionshape as SS
                got = SS.scaled({"ctrl": rec["pts"], "curves": cv}, sx, sy)
                if got is None:
                    return None
                cv = got["curves"]
                if sx * sy < 0:                 # (a mirror: in the old order)
                    cv = SS.reversed_shape(got["ctrl"], cv)[1]
                return S.poly_record(r, [moved(p) for p in
                                         S.poly_ctrl_world(rec)], curves=cv)
            return S.poly_record(r, new)
        if rec.get("kind") == "pad":
            ang = math.radians(float(rec.get("angle", 0.0)))
            ext = _frame(plan, ang)
            if not _box_ok(plan, ang, ext) or \
                    abs((ext[1] - ext[0]) - (ext[3] - ext[2])) > TOL:
                return None                   # a pad stays square
            r["w"] = round(ext[1] - ext[0], 4)
            mid = _unframe((ext[0] + ext[1]) / 2, (ext[2] + ext[3]) / 2, ang)
            r["x"], r["y"] = round(mid[0], 4), round(mid[1], 4)
            return r
        if rec.get("m"):
            return r if (lo_moved or hi_moved) else None
        t = "beam"                     # a strip: its width like a beam's
    if t == "beam" and rec["type"] == "beam" and rec.get("m"):
        # a CURVED beam (phase 2): its depth only, as a curved strip's
        if lo_moved or hi_moved:
            r["h"] = size(float(rec["h"]), zr[1] - zr[0], z1n - z0n)
        return r if r != rec else None
    if t == "beam":
        (ax, ay), (bx, by) = rec["a"], rec["b"]
        ang = math.atan2(by - ay, bx - ax)
        ext = _frame(plan, ang)
        _a0, _a1, v0, v1 = _frame([(ax, ay), (bx, by)], ang)
        width = ext[3] - ext[2]
        old = float(rec["w"]) - (0.0 if rec["type"] == "footing" else 2 * sh)
        if abs(width - old) > TOL:
            r["w"] = size(float(rec["w"]), old, width)
            # the axis moves to the middle of the new width
            shift = (ext[2] + ext[3]) / 2 - v0
            dx, dy = _unframe(0.0, shift, ang)
            r["a"] = [round(ax + dx, 4), round(ay + dy, 4)]
            r["b"] = [round(bx + dx, 4), round(by + dy, 4)]
        if rec["type"] == "beam" and (lo_moved or hi_moved):
            r["h"] = size(float(rec["h"]), zr[1] - zr[0], z1n - z0n)
        return r if r != rec else None
    if t == "slab":
        cs = rec["corners"]
        ox0, ox1 = min(p[0] for p in cs), max(p[0] for p in cs)
        oy0, oy1 = min(p[1] for p in cs), max(p[1] for p in cs)
        nx0, nx1 = min(p[0] for p in plan), max(p[0] for p in plan)
        ny0, ny1 = min(p[1] for p in plan), max(p[1] for p in plan)
        if ox1 - ox0 < 1e-6 or oy1 - oy0 < 1e-6:
            return None
        sx, sy = (nx1 - nx0) / (ox1 - ox0), (ny1 - ny0) / (oy1 - oy0)

        def pt(p):
            return [round(nx0 + (p[0] - ox0) * sx, 4),
                    round(ny0 + (p[1] - oy0) * sy, 4)]
        r["corners"] = [pt(p) for p in cs]
        r["holes"] = [[pt(p) for p in h] for h in rec.get("holes") or []]
        if r.get("ctrl") or r.get("hole_curves"):   # a slab with arcs: a
            from . import curved         # uniform scale keeps them (radii
            r = curved.transformed(      # scaled); a stretch can't — the
                r, pt, sx if abs(sx - sy) < 1e-4 else None,  # fine polygon
                before=rec)              # plain
        if lo_moved or hi_moved:
            r["t"] = size(float(rec["t"]), zr[1] - zr[0], z1n - z0n)
        return r
    return None


def adopt(doc: dict, groups) -> tuple[dict | None, list[str]]:
    """What the host's tools did to ArchXQ's elements, put into ``doc``:
    (the new document — None when nothing of ours moved —, notes for the
    user). An element moved / turned: its record follows. A copy (a group
    of an element whose original is still in place): a new element, with
    the original's material. A motion a record can't hold: the record
    stays, the rebuild puts it back (noted)."""
    from .compat import _rec, kind_of
    seen: dict = {}
    fseen: dict = {}                    # FOLLOW's: only its copies count
    for g in groups:
        k = kind_of(g)
        if k not in ADOPT and k not in FOLLOW:
            continue
        r = _rec(g)
        if not r.get("id") or not r.get("ref"):
            continue
        (seen if k in ADOPT else fseen).setdefault(
            (r["id"], r.get("k", 0)), []).append(g)
    fcopies: list = []                  # (id, motion) of FOLLOW's
    for (eid, _k), gs in fseen.items():
        ms = [motion(g) for g in gs]
        if None not in ms:              # moved, not copied: it follows
            continue
        fcopies += [(eid, m) for m in ms if m not in (None, "bad")]
    moves: dict = {}            # id → motion of the element itself
    copies: list = []           # (id, motion) — a new element each
    scaled: list = []           # (id, group) — not a rigid motion: Scale?
    for (eid, _k), gs in seen.items():
        ms = [motion(g) for g in gs]
        if not any(ms):
            continue
        stays = None in ms
        for g, m in zip(gs, ms):
            if m is None:
                continue
            if m == "bad":
                scaled.append((eid, g))
            elif not stays:
                stays = True            # the next ones are its copies
                if eid not in moves:
                    moves[eid] = m      # the element itself went there
                elif not _same(moves[eid], m):
                    copies.append((eid, m))
                # (another group of the same element, gone with it: done)
            else:
                copies.append((eid, m))
    # an element of several groups copied once per group: once
    copies = list(dict.fromkeys(
        (i, (round(m[1][0], 3), round(m[1][1], 3), round(m[0], 2)))
        for i, m in copies))
    fcopies = list(dict.fromkeys(
        (i, (round(m[1][0], 3), round(m[1][1], 3), round(m[0], 2)))
        for i, m in fcopies))
    if not (moves or copies or scaled or fcopies):
        return None, []
    # walls apart: a wall moved stretches the ones joined to it
    wall_ids = {w["id"] for w in doc.get("walls") or []}
    wmoves = {i: m for i, m in moves.items() if i in wall_ids}
    wcopies = [(i, k) for i, k in copies if i in wall_ids]
    wbad = sum(1 for i, _g in scaled if i in wall_ids)
    moves = {i: m for i, m in moves.items() if i not in wall_ids}
    copies = [(i, k) for i, k in copies if i not in wall_ids]
    scaled = [(i, g) for i, g in scaled if i not in wall_ids]
    doc, wnotes, wmap, omap = _adopt_walls(doc, wmoves, wcopies)
    notes = list(wnotes)
    st = doc.get("structure") or []
    by_id = {e["id"]: e for e in st}
    # the host's Scale: the element's new sizes, read from its group
    resized: dict = {}
    bad = 0
    for eid, g in scaled:
        r = by_id.get(eid)
        r = reshaped(r, g, doc) if r is not None else None
        if r is None:
            bad += 1
        else:
            resized[eid] = r
    bad += wbad
    auto =[i for i in list(moves) + [i for i, _ in copies]
            if by_id.get(i, {}).get("auto")]
    # a «Column row» (colrows.py): ALL its columns moved alike — the row
    # goes with them (its path); only some — those leave the row, where
    # they are (its next edit keeps them out)
    rows_moved, left = _rows_moved(doc, st, moves)
    new_st = []
    for e in st:
        if e["id"] in resized:
            e = resized[e["id"]]
        elif e["id"] in moves and not e.get("auto"):
            e = moved(e, moves[e["id"]])
            if e["id"] in left:
                e = {k: v for k, v in e.items()
                     if k not in ("row", "st", "part", "seg")}
            # a row's beam / footing moved on its own (its row stays): one
            # of its own now, where it is
            elif e.get("type") in ("beam", "footing") and e.get("row") \
                    and e["row"] not in rows_moved:
                e = {k: v for k, v in e.items()
                     if k not in ("row", "part", "seg")}
        elif e.get("type") in ("beam", "footing") \
                and e.get("row") in rows_moved:
            e = moved(e, rows_moved[e["row"]])   # its row moved: it goes too
        new_st.append(e)
    if rows_moved:
        doc = dict(doc, colrows=[
            dict(r, path=moved({"pts": r["path"]}, rows_moved[r["id"]])["pts"])
            if r["id"] in rows_moved else r
            for r in doc.get("colrows") or []])
    if left:
        n = len(left)
        notes.append(f"{n} column{'s' if n > 1 else ''} moved out of "
                     f"{'their' if n > 1 else 'its'} row — on {'their' if n > 1 else 'its'} own now")
    fresh, mats = [], (doc.get("materials") or {}).get("el") or {}
    for eid, key in copies:
        e = by_id.get(eid)
        if e is None or e.get("auto"):
            continue
        m = (key[2], (key[0], key[1]), 0.0)
        # (a copy of a row's column is a column of its own)
        r = {k: v for k, v in moved(e, m).items()
             if k not in ("id", "name", "row", "st", "part", "seg")}
        fresh.append((eid, r))
    for eid, key in fcopies:            # baseboards, curtains: with them
        e = by_id.get(eid)
        r = followed(e, key, wmap, omap) if e is not None else None
        if r is not None:
            fresh.append((eid, r))
    made = model.new_elements(new_st, [r for _i, r in fresh])
    doc = dict(doc, structure=new_st + made)
    if made and mats:
        el = dict(mats)
        for (eid, _r), n in zip(fresh, made):
            if eid in mats:
                el[n["id"]] = copy.deepcopy(mats[eid])
        doc["materials"] = dict(doc.get("materials") or {}, el=el)
    if auto:
        notes.append("an excavation's slab follows its excavation — it "
                     "stays")
    if resized:
        n = len(resized)
        notes.append(f"{n} element{'s' if n > 1 else ''} resized")
    if bad:
        notes.append("that shape can't be kept on this ArchXQ element "
                     "(stretched askew, tilted, mirrored…) — use its "
                     "window (double-click)")
    n_mv, n_cp = sum(1 for i in moves if not by_id.get(i, {}).get("auto")), \
        len(made)
    if n_mv:
        notes.insert(0, f"{n_mv} element{'s' if n_mv > 1 else ''} moved")
    if n_cp:
        notes.insert(0 if not n_mv else 1,
                     f"{n_cp} cop{'ies' if n_cp > 1 else 'y'} made")
    return doc, notes


def _rows_moved(doc: dict, st: list, moves: dict) -> tuple[dict, set]:
    """({row id: motion} — rows whose every column moved alike, the ids of
    a row's columns moved on their own)."""
    rows = {r["id"]: r for r in doc.get("colrows") or []}
    if not rows or not moves:
        return {}, set()
    of: dict = {}
    for e in st:
        r = rows.get(e.get("row"))
        # (a row's own: its columns — a row of footings', its footings)
        prim = "footing" if (r or {}).get("what") == "footings" else "column"
        if r is not None and e.get("type") == prim \
                and e.get("level") == r["level"]:
            of.setdefault(e["row"], []).append(e["id"])
    whole, left = {}, set()
    for rid, ids in of.items():
        ms = [moves.get(i) for i in ids]
        if not any(ms):
            continue
        if all(ms) and all(_same(ms[0], m) for m in ms[1:]):
            whole[rid] = ms[0]
        else:
            left |= {i for i, m in zip(ids, ms) if m}
    return whole, left


def _adopt_walls(doc: dict, moves: dict, copies: list) -> tuple[dict, list]:
    """Walls the host moved / turned / copied: moved (shifted only) →
    ``wallmove.move`` stretches the walls joined to them; turned → the
    wall alone; a copy → a new wall with copies of its openings."""
    from . import wallmove
    notes = []
    wmap: dict = {}           # (wall id, copy's key) → the copy's wall id
    omap: dict = {}           # (opening id, copy's key) → the copy's
    if not (moves or copies):
        return doc, notes, wmap, omap

    def moved(w, m):                    # a round wall's centre too
        r = globals()["moved"](w, m)
        if "c" in w:
            th, (tx, ty), _dz = m
            c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
            x, y = w["c"]
            r["c"] = [round(c * x - s * y + tx, 4), round(s * x + c * y + ty,
                                                          4)]
        return r
    by_id = {w["id"]: w for w in doc.get("walls") or []}
    shifts = {i: m[1] for i, m in moves.items()
              if abs(_angle(m[0])) < 0.01}
    turned = {i: m for i, m in moves.items() if i not in shifts}
    if shifts:
        doc, more = wallmove.move(doc, shifts)
        notes += more
    if turned:
        # the joined walls follow the turn (2026-10-14: a corner's end goes
        # with it, a T's end slides onto the new line) — a round wall turns
        # alone
        recs = {w["id"]: moved(w, turned[w["id"]]) for w in doc["walls"]
                if w["id"] in turned}
        doc, more = wallmove.reshape(doc, recs)
        doc = dict(doc, walls=[recs[w["id"]] if w["id"] in recs else w
                               for w in doc["walls"]])
        notes.append(f"{len(turned)} wall{'s' if len(turned) > 1 else ''} "
                     "turned")
        notes += more
    if copies:
        walls, ops = list(doc["walls"]), list(doc.get("openings") or [])
        n = 0
        pairs = []                      # (source, copy): it wears the same
        for eid, key in copies:
            w = by_id.get(eid)
            if w is None:
                continue
            m = (key[2], (key[0], key[1]), 0.0)
            r = {k: v for k, v in moved(w, m).items() if k not in ("id",
                                                                 "name")}
            nw = model.new_walls(walls, [r])[0]
            walls.append(nw)
            pairs.append((eid, nw["id"]))
            wmap[(eid, key)] = nw["id"]
            src = [o for o in doc.get("openings") or [] if o["wall"] == eid]
            made = model.new_openings(ops, [
                {k: v for k, v in dict(o, wall=nw["id"]).items()
                 if k not in ("id", "name")} for o in src])
            ops += made
            for o, no in zip(src, made):       # (its curtain's window)
                omap[(o["id"], key)] = no["id"]
                pairs.append((o["id"], no["id"]))
            n += 1
        doc = dict(doc, walls=walls, openings=ops)
        from . import materials
        doc = materials.carry(doc, pairs)
        if n:
            notes.append(f"{n} wall cop{'ies' if n > 1 else 'y'} made")
    return doc, notes, wmap, omap


def _key_near(table: dict, eid: str, key) -> str | None:
    """``table[(eid, k)]`` for the copy's key ``k`` nearest ``key`` — the
    same copy (its groups' motions read apart: a rounding's last digit)."""
    for (i, k), v in table.items():
        if i == eid and abs(k[0] - key[0]) < TOL and abs(k[1] - key[1]) \
                < TOL and abs(_angle(k[2] - key[2])) < 0.02:
            return v
    return None


def followed(e: dict, key, wmap: dict, omap: dict) -> dict | None:
    """The new record of a copy of ``e`` — a baseboard / crown on walls' faces,
    a curtain on a window — made by the copy ``key`` (tx, ty, turn): on the
    walls / openings that copy made. None: what it hangs on was not copied
    with it (a baseboard copied alone: it stays on its walls, as before)."""
    m = (key[2], (key[0], key[1]), 0.0)
    drop = ("id", "name", "row", "st", "part", "seg")
    if e.get("type") == "profile":
        how = e.get("how")
        if how == "face":
            faces = [[_key_near(wmap, f[0], key), *f[1:]]
                     for f in e.get("faces") or []]
            faces = [f for f in faces if f[0] is not None]
            if not faces:
                return None
            r = {k: v for k, v in moved(e, m).items() if k not in drop}
            r["faces"] = faces
            return r
        if how in ("points", "line"):           # its own path: moved
            return {k: v for k, v in moved(e, m).items() if k not in drop}
        return None                 # on an element, a room: they say where
    if e.get("type") == "fceiling":     # into the room the copy is in
        return {k: v for k, v in moved(e, m).items() if k not in drop}
    if e.get("type") == "drapery":
        r = {k: v for k, v in e.items() if k not in drop}
        if e.get("op"):
            op = _key_near(omap, e["op"], key)
            if op is None:
                return None
            r["op"] = op
        if e.get("wall"):
            w = _key_near(wmap, e["wall"], key)
            if w is None:
                return None
            r["wall"] = w
        return r if (r.get("op") or r.get("wall")) else None
    return None
