# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The level worked on, OVER the ghost (his test, 24/11/2026).

The ghost's green lines are painted over the view: a slab, an opening cut in
it, a wall made right on the level below's lines went under the green — «what
is cut already and what is not, nobody can tell». The plan's own lines of this
level are painted again, over the green, where they can be seen: green is left
only where this level has nothing yet."""
from __future__ import annotations

#: what is painted again beside the walls and the slabs (the rest is under a
#: slab, or over the walls)
KINDS = ("column", "stair", "ramp", "guard")


def _clear_of(segs: list, bodies: list) -> list:
    """The pieces of ``segs`` not under the walls' ``bodies`` (outlines) —
    a slab's edge inside a wall stays hidden, as with no ghost."""
    if not bodies or not segs:
        return segs
    try:
        from shapely.geometry import LineString, Polygon
        from shapely.ops import unary_union
        # 2 mm in: an edge right on a wall's face is seen
        cover = unary_union([Polygon(o, h).buffer(0) for o, h in bodies
                             if len(o) >= 3]).buffer(-0.002, join_style=2)
    except Exception:  # noqa: BLE001 — none: whole, drawn all the same
        return segs
    out = []
    for a, b in segs:
        try:
            left = LineString([a, b]).difference(cover)
        except Exception:  # noqa: BLE001
            out.append((a, b))
            continue
        for g in getattr(left, "geoms", [left]):
            c = list(getattr(g, "coords", ()))
            if len(c) >= 2 and g.length > 0.004:
                out.append((c[0], c[-1]))
    return out


def _sides(loop) -> list:
    loop = [tuple(p[:2]) for p in loop]
    return list(zip(loop, loop[1:] + loop[:1]))


def own_lines(doc: dict, lid: str, shown, elevations) -> list:
    """[((x, y), (x, y))…] — level ``lid``'s lines in plan. ``shown``: the
    ids of what is on screen (a part switched off, an element hidden: not)."""
    from . import structure as S
    from . import walls as W
    walls = [w for w in doc.get("walls") or []
             if w["level"] == lid and w["id"] in shown]
    mine = [e for e in doc.get("structure") or []
            if e.get("level") == lid and e.get("id") in shown]
    bodies = [(pc["outer"], list(pc.get("holes") or []))
              for pcs in W.plan(walls).values() for pc in pcs]
    rest = [e for e in mine if e.get("type") in KINDS]
    loops = S.level_plan_loops(dict(doc, walls=walls, structure=rest), lid)
    out = [s for lp in loops for s in _sides(lp)]
    try:
        out += [tuple(m) for m in S.level_plan_marks(
            dict(doc, structure=rest), lid)]
    except Exception:  # noqa: BLE001 — their marks only
        pass
    # the slabs, as they are cut (their openings, the stairs' ways through)
    slabs = [e for e in mine if e.get("type") == "slab"
             and not e.get("ceiling")]
    if not slabs:
        return out
    try:
        cuts = S.flight_cuts(doc, elevations).get(lid)
    except Exception:  # noqa: BLE001
        cuts = None
    segs = []
    for s in slabs:
        parts = [{"outer": s["corners"], "holes": s.get("holes") or []}]
        if cuts:
            try:
                from . import ramps as R
                parts = R.cut_slab(
                    [tuple(p) for p in s["corners"]],
                    [[tuple(p) for p in h] for h in s.get("holes") or []],
                    cuts) or parts
            except Exception:  # noqa: BLE001 — as drawn
                pass
        for pc in parts:
            for lp in [pc["outer"]] + list(pc.get("holes") or []):
                segs += _sides(lp)
    return out + _clear_of(segs, bodies)
