# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A CHANGE REBUILDS (his test, 18/11/2026: a beam's Apply took ~2.9 s
on the corporate building — the whole building, 515 pieces, computed again
for one beam). Pure: no Qt, no host.

``struct_only(old, new)``: when the ONLY difference between two documents
is in columns, beams and footings, the ids that must be built again — the
changed ones and what is built FROM them — else None (the whole building,
as ever). What reads them, in ``structure.build``:

- a level's BEAMS are joined among themselves (``W.plan`` of all of them):
  one changed, the level's beams all;
- its STRIP footings likewise;
- its PROFILES «by element» run round its columns and beams (along.py):
  the level's profiles all;
- a GRID wall reads its level's columns and beams (gridwall.context), a
  light-FRAMED wall its beams (``frame_marks``): then the level's WALLS all
  (with their doors and windows) — all of them, not only those: a wall's
  joints with its neighbours are drawn from the neighbours' faces
  (seams.hidden_edges, one level at a time).

Nothing on another level reads them; the ground under the deepest footing
follows in ``ui._commit_all`` (``_ground_follows``), as before."""
from __future__ import annotations

#: what this path rebuilds alone
KINDS = ("column", "beam", "footing")
#: what is never compared (rebuilt from the rest: ``ui._with_built``)
SKIP = ("structure", "built")


def bare(v):
    """``v`` with every dict's keys set to None left out: a key at None is
    the key not there (a typed wall comes out of ``model.typed`` with
    «frame»: None, the stored one without it — every document with wall
    types read as «the walls changed», and nothing took the quick path:
    his corporate building, 18/11/2026)."""
    if isinstance(v, dict):
        return {k: bare(x) for k, x in v.items() if x is not None}
    if isinstance(v, (list, tuple)):
        return [bare(x) for x in v]
    return v


def same(a, b) -> bool:
    """``a`` and ``b`` the same, a key at None being no key."""
    return a == b or bare(a) == bare(b)


#: what a roof ON BEAMS takes from them (roofbeams.settle) — that alone
#: changed, it is built with them
SETTLED = ("zb", "bw", "ow", "_cols")


def _on_beams(e) -> bool:
    return isinstance(e, dict) and e.get("type") == "roof"         and e.get("zmode") == "beams"


def _settled(a, b) -> bool:
    """``a`` → ``b`` a roof on beams that only followed its beams."""
    if not (_on_beams(a) and _on_beams(b)):
        return False
    return same({k: v for k, v in a.items() if k not in SETTLED},
                {k: v for k, v in b.items() if k not in SETTLED})


def struct_only(old: dict, new: dict):
    """The ids to build again (a set), or None: rebuild it all."""
    keys = (set(old) | set(new)) - set(SKIP)
    if any(not same(old.get(k), new.get(k)) for k in keys):
        return None
    a = {e.get("id"): e for e in old.get("structure") or []}
    b = {e.get("id"): e for e in new.get("structure") or []}
    if None in a or None in b:
        return None
    diff = {i for i in set(a) | set(b) if not same(a.get(i), b.get(i))}
    if not diff:
        return None
    # (a roof on beams that followed them: built again with them)
    roofs = {i for i in diff if _settled(a.get(i), b.get(i))}
    recs = [e for i in diff - roofs for e in (a.get(i), b.get(i))
            if e is not None]
    if any(e.get("type") not in KINDS for e in recs):
        return None
    lids = {e.get("level") for e in recs}
    beams = {e.get("level") for e in recs if e.get("type") == "beam"}
    walls = new.get("walls") or []
    if any(w.get("id") is None for w in walls):
        return None
    # the levels whose walls read what changed: a grid wall (columns and
    # beams), a framed wall (beams)
    read = {w.get("level") for w in walls
            if (w.get("level") in lids and w.get("gw") and not w.get("cw"))
            or (w.get("level") in beams and w.get("frame"))}
    redo = {w["id"] for w in walls if w.get("level") in read}
    # (a wall is built with its doors and windows: their groups go too)
    out = set(diff) | redo | {o.get("id") for o in new.get("openings") or []
                              if o.get("wall") in redo}
    strips = {e.get("level") for e in recs if e.get("type") == "footing"
              and e.get("kind") == "strip"}
    for e in new.get("structure") or []:
        lv, t = e.get("level"), e.get("type")
        if (t == "beam" and lv in beams) \
                or (t == "footing" and e.get("kind") == "strip"
                    and lv in strips) \
                or (t == "profile" and lv in lids) \
                or t in ("drapery", "fceiling") \
                or (_on_beams(e) and lv in lids):
            # (a curtain: the ceiling over it, the columns, the mouldings)
            # (a feature ceiling: the slab over it, a plain ceiling)
            # (a roof ON BEAMS: on them, its downpipes down the columns)
            out.add(e["id"])
    return out


def pattern_only(old: dict, new: dict):
    """The ids to build again (a set) when the ONLY change is the pattern
    of some walls (29/11/2026: a card picked in the Patterns library made
    the whole building again — ~3.5 s on the corporate one, for one wall)
    — else None. Those walls' LEVELS: their walls all, with their doors
    and windows (a wall's joints are drawn from its neighbours' faces,
    one level at a time — as ``struct_only`` does for a grid wall); a
    pattern is built with its wall (its group carries the wall's id)."""
    keys = (set(old) | set(new)) - {"built", "walls"}
    if any(not same(old.get(k), new.get(k)) for k in keys):
        return None
    wa, wb = old.get("walls") or [], new.get("walls") or []
    ids = [w.get("id") for w in wb]
    if None in ids or [w.get("id") for w in wa] != ids:
        return None
    changed = set()
    for a, b in zip(wa, wb):
        if same(a, b):
            continue
        if not same({k: v for k, v in a.items() if k != "pattern"},
                    {k: v for k, v in b.items() if k != "pattern"}):
            return None
        changed.add(b["id"])
    if not changed:
        return None
    lids = {w.get("level") for w in wb if w["id"] in changed}
    redo = {w["id"] for w in wb if w.get("level") in lids}
    return redo | {o.get("id") for o in new.get("openings") or []
                   if o.get("wall") in redo}


def openings_only(old: dict, new: dict):
    """The ids to build again (a set) when the ONLY change is in doors,
    windows and gaps — else None. His test, 09/12/2026: a window's grip let
    go made the whole corporate building again, ~4.6 s, and Windows said
    «not responding» (PLANO_TEMPO_REAL.md, fase 3). What reads them:

    - their walls, built with them: their LEVELS' walls all, with their
      doors and windows (a wall's joints are drawn from its neighbours'
      faces, one level at a time — as ``pattern_only``); a corner window's
      other wall is on its level;
    - a glass grid in an opening (``e["op"]``), built from it;
    - a level's PROFILES run round its openings (``along.gaps``) and a
      CANOPY's height comes from the door under it (``canopy.auto_zh``):
      the level's profiles, and the canopies on its walls (``cwall``);
    - a layered SLAB's floor runs on under a DOOR (``structure.doorways``,
      sill 0): a door changed, the level's slabs.

    Nothing on another level reads them. (A slab's twin opening changes
    the slab: then not only openings — the whole building, as ever.)"""
    keys = (set(old) | set(new)) - {"built", "openings"}
    if any(not same(old.get(k), new.get(k)) for k in keys):
        return None
    a = {o.get("id"): o for o in old.get("openings") or []}
    b = {o.get("id"): o for o in new.get("openings") or []}
    if None in a or None in b:
        return None
    diff = {i for i in set(a) | set(b) if not same(a.get(i), b.get(i))}
    if not diff:
        return None
    walls = new.get("walls") or []
    if any(w.get("id") is None for w in walls):
        return None
    level_of = {w["id"]: w.get("level") for w in walls}
    recs = [o for i in diff for o in (a.get(i), b.get(i)) if o is not None]
    if any(o.get("wall") not in level_of for o in recs):
        return None                       # (its wall gone: unsure)
    lids = {level_of[o["wall"]] for o in recs}
    redo = {w["id"] for w in walls if w.get("level") in lids}
    out = set(diff) | redo | {i for i, o in b.items()
                              if o.get("wall") in redo}
    door = any(float(o.get("sill", 0.0) or 0.0) <= 1e-9 for o in recs)
    for e in new.get("structure") or []:
        if e.get("id") is None:
            return None
        t, lv = e.get("type"), e.get("level")
        canopy = t == "roof" and e.get("kind") == "canopy"
        if (t in ("glazing", "drapery") and e.get("op") in diff) \
                or (canopy and e.get("cwall") in redo) \
                or (lv in lids and (t in ("profile", "drapery") or canopy
                                    or (door and t == "slab"))):
            out.add(e["id"])
    return out


#: m: two walls whose boxes come this close may share a joint — wider than
#: seams' own test (``_near``, 1 cm on the built faces), so none is missed
NEAR_M = 0.05


def _near(a, b, m=NEAR_M) -> bool:
    (al, ah), (bl, bh) = a, b
    return all(al[i] - m <= bh[i] and bl[i] - m <= ah[i] for i in range(3))


def openings_near(old: dict, new: dict, boxes: dict):
    """``openings_only`` narrowed to the walls an opening is on (tempo
    real, item 2 — PLANO_TEMPO_REAL.md §9: the whole level, 119 walls and
    108 openings on his corporate building, ~3.5 s for one window's grip).
    ``boxes``: {wall id: (lo, hi)} — where each wall of the scene stands
    now (its groups; an opening never changes its wall's outline).

    Returns ``(only, context)``, or None (unsure: ``openings_only``):

    - ``only``: rebuilt and swapped where they changed — the opening's
      wall, the walls TOUCHING it (their joints with it: seams.hidden_edges
      draws a wall's joints from its neighbours' faces), their doors and
      windows, and what ``openings_only`` takes besides the walls (glass
      grids, the level's profiles and canopies, a door's slabs);
    - ``context``: the walls touching those — built only for the joints
      of the ones in ``only``, never swapped (theirs would want the next
      ring).

    A corner window's other wall is the one joined at that corner: it
    changes too — one ring more round the walls of a corner window."""
    got = openings_only(old, new)
    if got is None:
        return None
    a = {o.get("id"): o for o in old.get("openings") or []}
    b = {o.get("id"): o for o in new.get("openings") or []}
    diff = {i for i in set(a) | set(b) if not same(a.get(i), b.get(i))}
    recs = [o for i in diff for o in (a.get(i), b.get(i)) if o is not None]
    walls = new.get("walls") or []
    level_of = {w["id"]: w.get("level") for w in walls}
    hit = {o["wall"] for o in recs}
    if not hit or any(i not in boxes for i in hit):
        return None

    def ring(ids) -> set:
        """The walls (with a box) touching any of ``ids`` on its level."""
        return {w["id"] for w in walls
                if w["id"] not in ids and w["id"] in boxes
                and any(level_of[w["id"]] == level_of[j]
                        and _near(boxes[w["id"]], boxes[j]) for j in ids)}
    if any(o.get("kind") == "window" and o.get("corner") in ("a", "b")
           for o in recs):
        hit |= ring(hit)
    swap = hit | ring(hit)
    context = ring(swap)
    lids = {level_of[o["wall"]] for o in recs}
    level = {w["id"] for w in walls if w.get("level") in lids}
    on_level = {o["id"] for o in new.get("openings") or []
                if o.get("wall") in level}
    only = (set(got) - level - on_level) | swap | diff | {
        o["id"] for o in new.get("openings") or []
        if o.get("wall") in swap}
    # a DOOR's slabs: only one whose floor runs on under it reads it — a
    # slab with layers or joists (structure.doorways) under the door's
    # wall; the level's every slab took ~1 s of a door on his corporate
    # building (tempo real, 11/12/2026)
    only -= {e.get("id") for e in new.get("structure") or []
             if e.get("type") == "slab" and e.get("id") in only
             and e.get("level") in lids and not _reads_door(e, hit, boxes)}
    return only, context


def _reads_door(s: dict, walls, boxes: dict, m: float = 0.5) -> bool:
    """Whether slab ``s`` may run its floor under a door of ``walls``: it
    has layers or joists, and its corners come
    within ``m`` of one of those walls (their boxes). Unsure: True. (Its
    type's layers and joists are its own once read — model.load; ``type``
    is «slab», its type is ``stype``.)"""
    try:
        from . import structure as S
        if len(S.slab_layers(s)) <= 1 and S.slab_frame(s) is None:
            return False
        pts = [(float(p[0]), float(p[1])) for p in s.get("corners") or ()]
    except Exception:  # noqa: BLE001
        return True
    if len(pts) < 3:
        return True
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    x1, y1 = max(p[0] for p in pts), max(p[1] for p in pts)
    for i in walls:
        lo, hi = boxes[i]
        if lo[0] - m <= x1 and x0 - m <= hi[0] \
                and lo[1] - m <= y1 and y0 - m <= hi[1]:
            return True
    return False


#: m: a wall whose plan comes this close to another's may join it (its
#: ends reach to the other's face, a corner closed) — read with it
TOUCH_M = 0.6


def _rec_box(w):
    """A straight wall's plan box from its record (its line widened by its
    thickness, either side) — None for another kind."""
    if w.get("kind", "line") != "line":
        return None
    try:
        (ax, ay), (bx, by) = w["a"], w["b"]
        t = float(w.get("t") or 0.0)
    except (KeyError, TypeError, ValueError):
        return None
    return ((min(ax, bx) - t, min(ay, by) - t),
            (max(ax, bx) + t, max(ay, by) + t))


def walls_touching(doc: dict, wall_ids, boxes: dict, m: float = TOUCH_M):
    """The walls of ``wall_ids``' levels that may touch them — ``wall_ids``
    as their records say NOW and as they stand in the scene (``boxes``:
    compat.wall_boxes) — or None (unsure: a curved one changed, one of
    them unknown). A wall of the level with no box nor straight record
    is taken in (it costs little, it is never missed)."""
    walls = {w["id"]: w for w in doc.get("walls") or []}
    want = set(wall_ids)
    if not want or any(i not in walls for i in want):
        return None

    def plan(i):
        b = boxes.get(i)
        return None if b is None else ((b[0][0], b[0][1]),
                                       (b[1][0], b[1][1]))
    targets = []
    for i in want:
        r, b = _rec_box(walls[i]), plan(i)
        if r is None:
            return None                  # (a curved one: unsure)
        if b is not None:
            r = ((min(r[0][0], b[0][0]), min(r[0][1], b[0][1])),
                 (max(r[1][0], b[1][0]), max(r[1][1], b[1][1])))
        targets.append((walls[i].get("level"), r))
    out = set(want)
    for i, w in walls.items():
        if i in out:
            continue
        b = plan(i) or _rec_box(w)
        for lv, (lo, hi) in targets:
            if w.get("level") != lv:
                continue
            if b is None or (lo[0] - m <= b[1][0] and b[0][0] - m <= hi[0]
                             and lo[1] - m <= b[1][1]
                             and b[0][1] - m <= hi[1]):
                out.add(i)
                break
    return out


def walls_near(old: dict, new: dict, boxes: dict, els: dict | None = None):
    """When the ONLY change is in walls (tempo real item 3, 11/12/2026 — a
    wall's thickness on his corporate building rebuilt all of it): returns
    ``(only, context)`` as ``openings_near``, or None (the whole building,
    as ever):

    - ``only``: the walls changed, the walls that may touch them (their
      joins: walls_touching — their ends follow), the doors and windows of
      all those, and every element of their levels but the walls (a slab
      is trimmed by them, a roof's gable end fills them, a low wall stops
      at their faces, a profile runs along them…) and the canopies on them
      — with ``els`` (compat.element_boxes: where each stands), only the
      ones standing within ``REACH_M`` of those walls, as they stood and as
      they are now (the rest of the level read 1.2 s of a wall's thickness
      on his corporate building, 10/12/2026); one with no box: taken in;
    - ``context``: the walls touching those, built for their joints alone.

    None when a wall is gone or changed level (the walls it left are not
    known), a curved wall changed, or anything else changed too (a slab or
    a roof that followed the walls — fitwalls)."""
    keys = (set(old) | set(new)) - {"built", "walls"}
    if any(not same(old.get(k), new.get(k)) for k in keys):
        return None
    a = {w.get("id"): w for w in old.get("walls") or []}
    b = {w.get("id"): w for w in new.get("walls") or []}
    if None in a or None in b:
        return None
    diff = {i for i in set(a) | set(b) if not same(a.get(i), b.get(i))}
    if not diff or any(i not in b for i in diff):
        return None
    if any(i in a and a[i].get("level") != b[i].get("level") for i in diff):
        return None
    swap = walls_touching(new, diff, boxes)
    if swap is None:
        return None
    ring = walls_touching(new, swap, boxes)
    if ring is None:
        return None
    lids = {b[i].get("level") for i in diff}
    ops = {o.get("id") for o in new.get("openings") or []
           if o.get("wall") in swap}
    if None in ops:
        return None
    out = set(swap) | ops
    # the THICKEST wall is read far off: the level's by its slabs' trim and
    # its roofs, the whole project's by gutters, chimneys, dormers, solar
    # panels… (structure, roof*.py) — it changed: the whole building (the
    # project's), every element of the level (its own); 10/12/2026
    def thickest(doc, lid=None) -> float:
        return max((float(w.get("t") or 0.0) for w in doc.get("walls") or []
                    if lid is None or w.get("level") == lid), default=0.0)
    if abs(thickest(old) - thickest(new)) > 1e-9:
        return None
    level_wide = any(abs(thickest(old, lv) - thickest(new, lv)) > 1e-9
                     for lv in lids)
    # (more than its shape changed — its frame, grid, layers, kind…, read
    # level-wide by its neighbours' sills and frames: every element too)
    shape = {"a", "b", "t", "height", "base", "align", "side", "name"}
    level_wide = level_wide or any(
        k not in shape for i in diff if i in a
        for k in set(a[i]) | set(b[i]) if not same(a[i].get(k), b[i].get(k)))
    zone = _zone(new, swap, boxes) if els is not None and not level_wide \
        else None

    def near(e) -> bool:
        """On a changed wall's level, and (``els``) standing near them."""
        if zone is None:
            return True
        b = els.get(e["id"])
        if b is None:
            return True                       # (unsure: taken in)
        (lo, hi) = b
        return any(z0[0] - REACH_M <= hi[0] and lo[0] - REACH_M <= z1[0]
                   and z0[1] - REACH_M <= hi[1] and lo[1] - REACH_M <= z1[1]
                   for z0, z1 in zone)
    for e in new.get("structure") or []:
        if e.get("id") is None:
            return None
        # (a feature ceiling: its room is the walls' — a wall far off may
        # close it or open it)
        if (e.get("level") in lids
                and (near(e) or e.get("type") == "fceiling")) \
                or e.get("cwall") in swap \
                or (e.get("type") in ("glazing", "drapery")
                    and e.get("op") in ops):
            out.add(e["id"])
    for key in ("guards", "glazing", "profiles", "copies"):
        for e in new.get(key) or []:
            if isinstance(e, dict) and e.get("id") is not None and (
                    (e.get("level") in lids and near(e))
                    or e.get("op") in ops):
                out.add(e["id"])
    return out, ring - swap


#: m: an element of a changed wall's level this close to it (its box)
#: may read it — a slab's edge, a roof's overhang and gable, a low wall's
#: end, a profile along it
REACH_M = 1.0

#: m: round a changed ROOF (its outline + its overhang), what may read it —
#: a wall under its gable, a roof it cuts or that cuts it, a downpipe
#: landing on it, a column or a low wall standing on it
ROOF_REACH_M = 1.5


def _roof_zone(rec, box):
    """A roof's plan box: from its record (corners + overhang) and from
    where it stands in the scene (``box``) — None if neither."""
    out = []
    if box is not None:
        lo, hi = box
        out.append(((lo[0], lo[1]), (hi[0], hi[1])))
    try:
        pts = [(float(p[0]), float(p[1])) for p in rec.get("corners") or ()]
        o = max(float(rec.get("overhang") or 0.0),
                float(rec.get("eave2") or 0.0), 0.0)
    except (TypeError, ValueError, IndexError):
        pts, o = [], 0.0
    if len(pts) >= 3:
        out.append(((min(p[0] for p in pts) - o, min(p[1] for p in pts) - o),
                    (max(p[0] for p in pts) + o, max(p[1] for p in pts) + o)))
    return out or None


def roofs_near(old: dict, new: dict, boxes: dict, els: dict):
    """When the ONLY change is in roofs (tempo real, the roofs — 11/12/2026:
    a roof's overhang grip let go rebuilt all 46 roofs of his roofs file,
    ~3 s): returns ``(only, context)`` as ``walls_near``, or None (the
    whole building, as ever). ``boxes``: compat.wall_boxes; ``els``:
    compat.element_boxes.

    What reads a roof, all within ``ROOF_REACH_M`` of it (as it stood and
    as its record says now):

    - its level's WALLS (a gable end fills them up to it, a framed wall
      stops under it): those near it, the walls touching them (their
      joints), their doors and windows; the next ring read for the joints;
    - its level's other elements near it (a roof cutting it or cut by it,
      a column or a low wall standing on it, a profile…), and the lists
      ``walls_near`` reads (guards, glazing, profiles, copies);
    - ROOFS of any level near it (their downpipes land on it);
    - anything naming it (its id in its record).

    None when something else changed too, a roof changed level, or one is
    on beams (read with its beams: ``struct_only``)."""
    keys = (set(old) | set(new)) - {"built", "structure"}
    if any(not same(old.get(k), new.get(k)) for k in keys):
        return None
    a = {e.get("id"): e for e in old.get("structure") or []}
    b = {e.get("id"): e for e in new.get("structure") or []}
    if None in a or None in b:
        return None
    diff = {i for i in set(a) | set(b) if not same(a.get(i), b.get(i))}
    if not diff:
        return None
    recs = [e for i in diff for e in (a.get(i), b.get(i)) if e is not None]
    if any(e.get("type") != "roof" or e.get("zmode") == "beams"
           for e in recs):
        return None
    if any(i in a and i in b and a[i].get("level") != b[i].get("level")
           for i in diff):
        return None
    zone = []
    for i in diff:
        for e in (a.get(i), b.get(i)):
            if e is None:
                continue
            z = _roof_zone(e, els.get(i))
            if z is None:
                return None
            zone += z
    lids = {e.get("level") for e in recs}

    def near(box) -> bool:
        if box is None:
            return True                       # (unsure: taken in)
        lo, hi = box
        m = ROOF_REACH_M
        return any(z0[0] - m <= hi[0] and lo[0] - m <= z1[0]
                   and z0[1] - m <= hi[1] and lo[1] - m <= z1[1]
                   for z0, z1 in zone)
    walls = new.get("walls") or []
    if any(w.get("id") is None for w in walls):
        return None
    hit = {w["id"] for w in walls if w.get("level") in lids
           and near(boxes.get(w["id"]) or _rec_box3(w))}
    out = set(diff)
    ring = set()
    if hit:
        swap = walls_touching(new, hit, boxes)
        ring = None if swap is None else walls_touching(new, swap, boxes)
        if ring is None:
            # (a curved wall near it — a tower over a round room: who
            # touches it is not worked out; its level's walls all, their
            # joints among themselves — as ``openings_only``)
            swap = {w["id"] for w in walls if w.get("level") in lids}
            ring = set(swap)
        ops = {o.get("id") for o in new.get("openings") or []
               if o.get("wall") in swap}
        if None in ops:
            return None
        out |= swap | ops
    else:
        swap = set()
    names = [f'"{i}"' for i in diff]
    import json
    for e in new.get("structure") or []:
        i = e.get("id")
        if i is None:
            return None
        if i in out:
            continue
        if (e.get("level") in lids and near(els.get(i))) \
                or (e.get("type") == "roof" and near(els.get(i))) \
                or e.get("cwall") in swap:
            out.add(i)
            continue
        try:
            txt = json.dumps(e, default=str)
        except (TypeError, ValueError):
            out.add(i)
            continue
        if any(n in txt for n in names):
            out.add(i)
    for key in ("guards", "glazing", "profiles", "copies"):
        for e in new.get(key) or []:
            if isinstance(e, dict) and e.get("id") is not None and (
                    (e.get("level") in lids and near(els.get(e["id"])))
                    or e.get("op") in out):
                out.add(e["id"])
    return out, ring - swap


def walls_level(old: dict, new: dict, els: dict | None = None):
    """When walls of a level moved, went or came (the host's Move, Delete
    or Copy on them, adopted — tempo real 18/12/2026: ~5 s on his corporate
    building, all of it built again for one wall), with the slabs and roofs
    made over its walls following them (fitwalls — what ``walls_near``
    refuses): ``(only, context)`` — THEIR LEVELS whole, or None (the whole
    building, as ever).

    ``only``: every wall, door / window, element (structure, guards,
    glazing, profiles, copies) of those levels, what stands on their walls
    or in their openings (a canopy, a curtain), and — a roof followed — the
    roofs of any level within ``ROOF_REACH_M`` of it (their downpipes land
    on it) and anything naming it. Nothing on another level reads a level's
    walls (nine real changes of his building, every level: no piece of
    another level changed). ``context``: none (the level's walls are all
    in, their joints among themselves).

    None when anything else changed (a level, the project, a slab or roof
    by more than its outline, another kind of element), a slab / roof
    changed level or is on beams, or the project's THICKEST wall changed
    (read by gutters, chimneys, dormers… everywhere)."""
    import json
    keys = (set(old) | set(new)) - {"built", "walls", "openings",
                                    "structure"}
    if any(not same(old.get(k), new.get(k)) for k in keys):
        return None
    a = {w.get("id"): w for w in old.get("walls") or []}
    b = {w.get("id"): w for w in new.get("walls") or []}
    if None in a or None in b:
        return None
    diff = {i for i in set(a) | set(b) if not same(a.get(i), b.get(i))}
    if not diff:
        return None
    lids = {w.get("level") for i in diff for w in (a.get(i), b.get(i))
            if w is not None}
    if None in lids:
        return None

    def thickest(doc) -> float:
        return max((float(w.get("t") or 0.0) for w in doc.get("walls") or []),
                   default=0.0)
    if abs(thickest(old) - thickest(new)) > 1e-9:
        return None
    # doors / windows: each one changed is on a wall of those levels
    wla = {i: w.get("level") for i, w in a.items()}
    wlb = {i: w.get("level") for i, w in b.items()}
    oa = {o.get("id"): o for o in old.get("openings") or []}
    ob = {o.get("id"): o for o in new.get("openings") or []}
    if None in oa or None in ob:
        return None
    for i in set(oa) | set(ob):
        if same(oa.get(i), ob.get(i)):
            continue
        for o, lv in ((oa.get(i), wla), (ob.get(i), wlb)):
            if o is not None and lv.get(o.get("wall")) not in lids:
                return None
    # elements: only slabs / roofs of those levels whose OUTLINE followed
    sa = {e.get("id"): e for e in old.get("structure") or []}
    sb = {e.get("id"): e for e in new.get("structure") or []}
    if None in sa or None in sb:
        return None
    followed, roofs = set(), []
    for i in set(sa) | set(sb):
        x, y = sa.get(i), sb.get(i)
        if same(x, y):
            continue
        if x is None or y is None or x.get("type") != y.get("type") \
                or x.get("type") not in ("slab", "roof") \
                or x.get("level") not in lids \
                or y.get("level") != x.get("level") \
                or x.get("zmode") == "beams" or y.get("zmode") == "beams" \
                or any(not same(x.get(k), y.get(k))
                       for k in set(x) | set(y) if k != "corners"):
            return None
        followed.add(i)
        if x.get("type") == "roof":
            roofs += [(i, x), (i, y)]
    zone = []
    for i, e in roofs:
        z = _roof_zone(e, (els or {}).get(i))
        if z is None:
            return None
        zone += z

    def near_roof(i) -> bool:
        box = (els or {}).get(i)
        if box is None:
            return True                       # (unsure: taken in)
        lo, hi = box
        m = ROOF_REACH_M
        return any(z0[0] - m <= hi[0] and lo[0] - m <= z1[0]
                   and z0[1] - m <= hi[1] and lo[1] - m <= z1[1]
                   for z0, z1 in zone)
    swap = {i for i, lv in wla.items() if lv in lids} \
        | {i for i, lv in wlb.items() if lv in lids}
    ops = {i for i, o in oa.items() if o.get("wall") in swap} \
        | {i for i, o in ob.items() if o.get("wall") in swap}
    out = set(swap) | ops
    names = [f'"{i}"' for i in followed]
    for e in new.get("structure") or []:
        i = e["id"]
        if e.get("level") in lids or e.get("cwall") in swap \
                or e.get("op") in ops \
                or (zone and e.get("type") == "roof" and near_roof(i)):
            out.add(i)
            continue
        if names:
            try:
                txt = json.dumps(e, default=str)
            except (TypeError, ValueError):
                out.add(i)
                continue
            if any(n in txt for n in names):
                out.add(i)
    for key in ("guards", "glazing", "profiles", "copies"):
        for e in new.get(key) or []:
            if not isinstance(e, dict):
                continue
            if e.get("id") is None:
                return None
            if e.get("level") in lids or e.get("op") in ops:
                out.add(e["id"])
    return out, set()


def _rec_box3(w):
    """``_rec_box`` as a (lo, hi) pair like a scene box's (plan only)."""
    r = _rec_box(w)
    return None if r is None else ((r[0][0], r[0][1], 0.0),
                                   (r[1][0], r[1][1], 0.0))


def _zone(doc: dict, ids, boxes: dict):
    """The plan boxes of walls ``ids`` as they stand (``boxes``) and as
    their records say now — None if one has neither (unsure)."""
    walls = {w["id"]: w for w in doc.get("walls") or []
             if w.get("id") is not None}
    out = []
    for i in ids:
        got = False
        if i in boxes:
            lo, hi = boxes[i]
            out.append(((lo[0], lo[1]), (hi[0], hi[1])))
            got = True
        r = _rec_box(walls[i]) if i in walls else None
        if r is not None:
            out.append(r)
            got = True
        if not got:
            return None
    return out
