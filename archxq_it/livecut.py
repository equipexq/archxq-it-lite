# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What IngeTrazo 0.6.5 hangs on ArchXQ's elements stays when ArchXQ
rebuilds them: its live booleans (``core/live_cut.py``) and, below, its
terrain platforms — they stay (his rule, 10/12/2026: «convivência útil», whatever
the host offers works on ours too).

The host keeps, on the cut object (``ext["live_cut"]``), its geometry
before the cut (``base``) and the pieces that act on it; each piece
(hidden) names its object by ``uid``. Its Opening tool is the same thing.

Two things broke on an ArchXQ wall (seen live 10/12/2026):

* the cut changes the group's mesh, so the three points ArchXQ reads to
  tell a host Move (``edits.motion``) were no longer there: the wall was
  taken as «moved» and rebuilt in the same step — the hole gone at once,
  its piece shown again as a loose box. → :func:`where`: a cut object
  moves (and scales) by its matrix alone, so its motion is read from its
  ``xform``, never from its mesh.
* any rebuild of the element puts a NEW group in place of the old one:
  the cut stayed on the old. → :func:`carry` / :func:`hand_over`: the new
  group of the same element (id and part ``k``) takes the cut over — its
  own mesh as the new base, the pieces pointing at it — and the host
  makes the hole again in the new geometry. Undo gives the pieces back to
  the old group, which comes back with its cut as it was.

Nothing here is needed without IngeTrazo 0.6.5: no ``core.live_cut``, no
cut — every function does nothing.
"""
from __future__ import annotations

import copy

CUT = "live_cut"
CUTTER = "live_cutter"


def _api():
    try:
        from core import live_cut
        return live_cut
    except Exception:  # noqa: BLE001 — a host before 0.6.5
        return None


def data_of(group) -> dict | None:
    """The live-cut data of an object that owns it, or None."""
    ext = getattr(group, "ext", None)
    d = ext.get(CUT) if isinstance(ext, dict) else None
    if not isinstance(d, dict) or d.get("owner") != getattr(group, "uid",
                                                            None):
        return None
    return d


def where(group, was: list) -> list:
    """Where the points ``was`` (stamped where ArchXQ built the group) are
    now: a cut object is moved — and scaled — by its matrix only; its mesh
    is the host's to change (the cut, a «Cut opening» in it), so it is
    never read for this."""
    m = getattr(group, "xform", None)
    if m is None:
        return [tuple(p) for p in was]
    from PySide6.QtGui import QVector3D
    out = []
    for p in was:
        q = m.map(QVector3D(*p))
        out.append((q.x(), q.y(), q.z()))
    return out


def carry(old: list, new: list) -> list:
    """[(old group, new group)] — each live-cut object in ``old`` with the
    new group of the same element and part to take its cut over."""
    from .compat import _rec
    cut = [g for g in old if data_of(g) is not None]
    if not cut:
        return []

    def key(g):
        r = _rec(g)
        return (r.get("id"), r.get("k", 0))
    by = {}
    for g in new:
        by.setdefault(key(g), g)
    return [(o, by[key(o)]) for o in cut if key(o) in by
            and key(o)[0] is not None]


def hand_over(scene, pairs) -> list:
    """Moves each cut from its old group to its new one (call in a
    command's ``do``). Returns what :func:`give_back` needs."""
    L = _api()
    if L is None or not pairs:
        return []
    from PySide6.QtGui import QMatrix4x4
    by_uid = scene.groups_by_uid()
    done = []
    for o, n in pairs:
        d = data_of(o)
        if d is None:
            continue
        nd = copy.deepcopy(d)
        nd["owner"] = n.uid
        nd["base"] = L._base_json(n.mesh)
        nd["result_sig"] = ""            # made again on the new geometry
        nd["rel"] = {}
        nd["xform"] = L._values(QMatrix4x4())
        nd.pop("error", None)
        was_x, was_mesh = n.xform, n.mesh
        n.xform = QMatrix4x4()           # (built in the model's frame)
        n.component = False
        n.ext = dict(n.ext or {}, **{CUT: nd})
        moved = []
        for u in d.get("cutters") or ():
            c = by_uid.get(u)
            info = (getattr(c, "ext", None) or {}).get(CUTTER) \
                if c is not None else None
            if isinstance(info, dict):
                moved.append((c, info))
                c.ext = dict(c.ext, **{CUTTER: dict(info, target=n.uid)})
        done.append((n, was_x, was_mesh, moved))
    try:
        L.sync(scene)
    except Exception:  # noqa: BLE001 — at worst the hole is out of date
        pass
    return done


def give_back(scene, done) -> None:
    """Undoes :func:`hand_over` (call in the command's ``undo``)."""
    for n, was_x, was_mesh, moved in done:
        for c, info in moved:
            c.ext = dict(c.ext or {}, **{CUTTER: info})
        n.ext = {k: v for k, v in (n.ext or {}).items() if k != CUT}
        n.xform = was_x
        n.mesh = was_mesh                # (a redo cuts it again)


# ---- The host's terrain platforms (0.6.5, core/terrain_platform.py) -------
# The same rule for a «Platform» the host's Stamp leaves on ArchXQ's ground
# (the plot, an excavation, a paving): it is a group nested in the terrain
# group, which keeps its geometry before any platform (``ext["terrain"]``'s
# ``base``) and is made again from it after each command. ArchXQ's terrain
# rebuild (compat.commit_terrain) puts NEW groups in place: the platform
# went with the old one (seen live 10/12/2026). Now the new group of the
# same piece takes the platforms over, with its own mesh as the base, and
# the host stamps them again into it in the same step.

TERRAIN = "terrain"


def carry_platforms(old: list, new: list) -> list:
    """[(old group, new group)] — each terrain piece of ``old`` holding host
    platforms with the new group of the same piece (kind and id)."""
    try:
        from core import terrain_platform as TP
    except Exception:  # noqa: BLE001 — a host before 0.6.5
        return []
    from .compat import _rec, kind_of
    held = [g for g in old if TP.platforms_of(g)]
    if not held:
        return []

    def key(g):
        return (kind_of(g), _rec(g).get("id"))
    by = {}
    for g in new:
        by.setdefault(key(g), g)
    return [(o, by[key(o)]) for o in held if key(o) in by]


def hand_over_platforms(scene, pairs) -> list:
    """Moves the platforms from each old group to its new one (call in the
    command's ``do``; the host's follow-up stamps them after it)."""
    if not pairs:
        return []
    from core import terrain_platform as TP
    from PySide6.QtGui import QMatrix4x4
    done = []
    for o, n in pairs:
        plats = TP.platforms_of(o)
        if not plats:
            continue
        was = (n.ext, n.xform, n.component, list(n.children))
        entry = dict((o.ext or {}).get(TERRAIN) or {})
        entry.update(base=TP._pack(n.mesh), sig=[],
                     fp=TP.mesh_print(n.mesh))
        n.ext = dict(n.ext or {}, **{TERRAIN: entry})
        if n.xform is None:
            n.xform = QMatrix4x4()       # (a group that holds a placement)
            n.component = False
        for p in plats:
            o.children.remove(p)
            n.children.append(p)
        done.append((o, n, plats, was))
    if done:
        TP._dirty(scene)
    return done


def give_back_platforms(scene, done) -> None:
    """Undoes :func:`hand_over_platforms` (call in the command's ``undo``)."""
    for o, n, plats, was in done:
        for p in plats:
            if p in n.children:
                n.children.remove(p)
            if p not in o.children:
                o.children.append(p)
        n.ext, n.xform, n.component = was[0], was[1], was[2]
        n.children[:] = was[3]
    if done:
        from core import terrain_platform as TP
        TP._dirty(scene)
