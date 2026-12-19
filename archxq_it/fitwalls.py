# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""SLABS AND ROOFS THAT FOLLOW THEIR WALLS (0.13.1 — his project, 2026-10-18:
he pulled Level 4's walls 3 m out and the roof stayed on the old walls).

A slab made «Inside the walls» or a roof made «Over the walls» has as its
outline one of its level's blocks of walls (``structure.inside_walls_all``;
a pitched roof: ``structure.roof_corners`` of it). When that level's walls
change, such a slab / roof is made again over the walls as they are now —
the block that overlaps it most. Nothing is stored to say so: it is read
from the outline itself, so old projects follow too, and a slab or roof
whose corners were moved by hand (its outline no longer the walls') stays
as it is.

Pure data — no Qt; ``ui._commit_all`` runs ``sync`` before storing.
"""
from __future__ import annotations

import json

#: m — the same corner
SAME = 0.02


def _wall_key(w: dict) -> str:
    keep = {k: w.get(k) for k in ("kind", "a", "b", "c", "r", "m", "t",
                                  "align", "side", "cw")}
    return json.dumps(keep, sort_keys=True, default=str)


def _walls_of(doc: dict, lid: str) -> list:
    return [w for w in doc.get("walls") or [] if w.get("level") == lid]


def _sig(doc: dict, lid: str) -> list:
    return sorted(_wall_key(w) for w in _walls_of(doc, lid))


def _same_outline(a, b) -> bool:
    if len(a) != len(b):
        return False
    return all(any(abs(float(p[0]) - float(q[0])) <= SAME
                   and abs(float(p[1]) - float(q[1])) <= SAME for q in b)
               for p in a)


def _outlines(e: dict, walls: list, memo: dict | None = None) -> list:
    """The outlines this element would have if made over ``walls``.
    ``memo``: the blocks of these very walls, read once for every slab and
    roof of their level (each read them again: 1.6 s of a wall's thickness
    on his corporate building; tempo real item 3, 11/12/2026)."""
    from . import structure as S
    if memo is None:
        loops = S.inside_walls_all(walls)
    else:
        if id(walls) not in memo:
            memo[id(walls)] = (walls, S.inside_walls_all(walls))
        loops = memo[id(walls)][1]
    if e.get("type") == "roof":
        out = []
        for lp in loops:
            try:
                out.append(S.roof_corners(lp, e.get("kind", "flat")))
            except Exception:  # noqa: BLE001
                continue
        return out
    return loops


def _best(e: dict, outlines: list):
    """The outline standing where ``e`` stands (the most overlap)."""
    try:
        from shapely.geometry import Polygon
    except ImportError:
        return None
    src = Polygon(e["corners"])
    if not src.is_valid:
        src = src.buffer(0)
    best, area = None, 0.0
    for c in outlines:
        p = Polygon(c)
        if not p.is_valid:
            p = p.buffer(0)
        a = p.intersection(src).area
        if a > area:
            best, area = c, a
    return best if best is not None and area >= 0.3 * src.area else None


def _poly(loop):
    from shapely.geometry import Polygon
    p = Polygon(loop)
    return p if p.is_valid else p.buffer(0)


def _taken(e: dict, now, olds: list, st: list) -> bool:
    """Whether ``now`` — the walls round ``e`` as they are — swallowed
    ANOTHER block of walls that has a slab (a roof) of its own: a wall
    joining the lift to the house made the lift's little slab the whole
    floor, over the floor's slab — and an opening then cut one of the two
    (his house, 24/11/2026). Such a one stays as it is."""
    try:
        n, mine = _poly(now), _poly(e["corners"])
        for o in olds:
            if _same_outline(o, e["corners"]):
                continue
            p = _poly(o)
            if p.is_empty or n.intersection(p).area < 0.5 * p.area \
                    or mine.intersection(p).area >= 0.5 * p.area:
                continue                 # not in it / in it before too
            for x in st:
                if x.get("id") == e.get("id") \
                        or x.get("type") != e.get("type") \
                        or x.get("level") != e.get("level") \
                        or len(x.get("corners") or []) < 3:
                    continue
                if _poly(x["corners"]).intersection(p).area >= 0.3 * p.area:
                    return True
    except Exception:  # noqa: BLE001 — unsure: it follows, as before
        return False
    return False


def sync(before: dict, doc: dict) -> tuple[dict, int]:
    """(the document with its wall-made slabs / roofs over the walls as
    they are now, how many followed)."""
    st = doc.get("structure") or []
    targets = [e for e in st if e.get("type") in ("slab", "roof")
               and not e.get("auto") and len(e.get("corners") or []) >= 3]
    if not targets:
        return doc, 0
    old_by_id = {e.get("id"): e for e in before.get("structure") or []}
    changed: dict[str, bool] = {}
    moved = {}
    walls_was: dict = {}
    walls_now: dict = {}
    memo: dict = {}
    for e in targets:
        lid = e["level"]
        if lid not in changed:
            changed[lid] = _sig(before, lid) != _sig(doc, lid)
        if not changed[lid]:
            continue
        old = old_by_id.get(e.get("id"))
        # it must have been made over the walls as they WERE (and not just
        # now edited by hand)
        if old is None or not _same_outline(old["corners"], e["corners"]):
            continue
        if lid not in walls_was:
            walls_was[lid] = _walls_of(before, lid)
            walls_now[lid] = _walls_of(doc, lid)
        olds = _outlines(e, walls_was[lid], memo)
        if not any(_same_outline(e["corners"], c) for c in olds):
            continue
        now = _best(e, _outlines(e, walls_now[lid], memo))
        if now is not None and not _same_outline(now, e["corners"]) \
                and not _taken(e, now, olds, st):
            moved[e["id"]] = now
    if not moved:
        return doc, 0
    out = []
    for e in st:
        if e.get("id") in moved:
            e = dict(e, corners=[list(p) for p in moved[e["id"]]])
            # its holes stay where they were drawn (a stair's opening)
        out.append(e)
    return dict(doc, structure=out), len(moved)
