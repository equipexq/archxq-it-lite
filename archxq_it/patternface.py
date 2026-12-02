# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A «Pattern panel» (P3 D6, 30/11/2026 — PLANO_PADROES_P3.md): ANY flat
face — of an IngeTrazo group (standing, lying, sloped: a pergola's sloped
cover, a gable's triangle, a bench's side) or the TOP of one of ArchXQ's
slabs / walls / low walls (D6b) — made a panel of its own, pierced by a
pattern: its exact outline and holes, in its plane, its thickness and its
pattern edited as the others' (Tools ▸ Patterns, the right strip).

    {"type": "panel", "id", "name", "level", "x", "y", "z", "angle",
     "rings": [[[x, y, z]…] outer, [[…]…] holes…],   (off x, y, z)
     "t": its thickness, "keep": the face kept (the panel 1 mm in front of
     it) — else in its place (its front where the face was, its thickness
     behind), "pattern": {…} (patternwall.clean) — none: a plain plate,
     "on": {"el": id, "face": "top"}   (D6b: its outline that element's,
     made again at every build — it follows the element)}

Placed as a piece adopted (shaped.py): round its plan's middle, its
height over its level's floor — the host's Move / Rotate take it along
(edits.ADOPT). Pure (no Qt, no host): the Lite builds it too, a plain
plate (no patterns there).
"""
from __future__ import annotations

import math


def N_(text: str) -> str:
    """A text to translate where it is shown (i18n_extract reads it)."""
    return text


T_DEFAULT = 0.03                 # m, a new panel's thickness
T_MIN, T_MAX = 0.005, 0.60
KEEP_GAP = 0.001                 # m — the face kept: never coplanar
MAX_PTS = 4000                   # a face's points (more: not a «panel»)
ND = 5                           # decimals kept (1/100 mm)
FACES_ON = ("top",)              # D6b: the faces of our elements it takes
#: the elements a linked panel lies on (D6b): a slab (a ceiling, a block)
#: and a wall with a level top — a low wall follows the ground (steps,
#: a slope): none
ON_TYPES = ("slab", "wall")
WHY_SMALL = N_("That face is too small for a panel")
WHY_BIG = N_("That face has too many points for a panel")
WHY_FLAT = N_("That face is not flat — a panel needs a flat face")
#: D6b: an element whose top is not level
WHY_ON_SLAB = N_("That slab's top is not level — a panel lies on a level "
                 "top (a sloped cover: draw it in IngeTrazo, then click "
                 "its face)")
WHY_ON_WALL = N_("That wall's top is not level (a shape, a profile, a "
                 "grid, glass) — a panel lies on a level top")


# ---- vectors -----------------------------------------------------------------------------
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(v):
    n = math.sqrt(_dot(v, v))
    return (v[0] / n, v[1] / n, v[2] / n) if n > 1e-12 else None


def _newell(ring):
    nx = ny = nz = 0.0
    k = len(ring)
    for i in range(k):
        a, b = ring[i], ring[(i + 1) % k]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx / 2, ny / 2, nz / 2)


def basis(outer):
    """(origin, u, v, n) of a face's plane: ``n`` its front (the outline's
    turn, as the host draws it), ``u`` level in the plane (lying flat: x)
    — a sloped cover's pattern runs along its eaves —, ``v`` = n × u.
    None: no plane (a sliver)."""
    n = _unit(_newell(outer))
    if n is None:
        return None
    u = _unit(_cross((0.0, 0.0, 1.0), n))
    if u is None or abs(n[2]) > 0.999999:
        u = (1.0, 0.0, 0.0)
    v = _cross(n, u)
    return tuple(outer[0]), u, v, n


def plane(o, u, v, n):
    """``P`` / ``out_dir`` of the plane (as ``patterns.wall_plane``): s
    along u, z along v, c across (along n)."""
    def P(s, c, z):
        return (o[0] + u[0] * s + v[0] * z + n[0] * c,
                o[1] + u[1] * s + v[1] * z + n[1] * c,
                o[2] + u[2] * s + v[2] * z + n[2] * c)

    def out_dir(ds, dz, dc):
        return (u[0] * ds + v[0] * dz + n[0] * dc,
                u[1] * ds + v[1] * dz + n[1] * dc,
                u[2] * ds + v[2] * dz + n[2] * dc)
    return P, out_dir


def flat2d(rings, b):
    """The rings in the plane's (s, z)."""
    o, u, v, _n = b
    return [[(_dot(_sub(p, o), u), _dot(_sub(p, o), v)) for p in r]
            for r in rings]


def is_flat(rings, b, tol: float = 0.002) -> bool:
    o, _u, _v, n = b
    return all(abs(_dot(_sub(p, o), n)) <= tol for r in rings for p in r)


# ---- the record --------------------------------------------------------------------------
def _p3(p) -> list | None:
    try:
        q = [float(c) for c in list(p)[:3]]
    except (TypeError, ValueError):
        return None
    if len(q) < 3 or not all(math.isfinite(c) for c in q):
        return None
    return [round(c, ND) for c in q]


def from_rings(rings) -> tuple:
    """(the panel's {"x", "y", "z" (its lowest point, in the model),
    "rings"}, None) from a face's rings in the model — or (None, why)."""
    rs = [[_p3(p) for p in r] for r in rings or ()]
    rs = [r for r in rs if len(r) >= 3 and all(p is not None for p in r)]
    if not rs or len(rs[0]) < 3:
        return None, WHY_SMALL
    if sum(len(r) for r in rs) > MAX_PTS:
        return None, WHY_BIG
    b = basis(rs[0])
    if b is None:
        return None, WHY_SMALL
    if not is_flat(rs, b):
        return None, WHY_FLAT
    if area_of(rs) < 1e-4:
        return None, WHY_SMALL
    pts = [p for r in rs for p in r]
    cx = round((max(p[0] for p in pts) + min(p[0] for p in pts)) / 2, 4)
    cy = round((max(p[1] for p in pts) + min(p[1] for p in pts)) / 2, 4)
    z0 = round(min(p[2] for p in pts), 4)
    loc = [[[round(p[0] - cx, ND), round(p[1] - cy, ND), round(p[2] - z0, ND)]
            for p in r] for r in rs]
    return {"x": cx, "y": cy, "z": z0, "rings": loc}, None


def clean(e: dict) -> dict | None:
    """The panel's own keys as a file may hold them (``model.load``): None
    — nothing usable."""
    out: dict = {}
    try:
        out["t"] = round(min(max(float(e.get("t", T_DEFAULT)), T_MIN),
                             T_MAX), 4)
    except (TypeError, ValueError):
        out["t"] = T_DEFAULT
    out["keep"] = bool(e.get("keep"))
    on = e.get("on")
    if isinstance(on, dict) and isinstance(on.get("el"), str) \
            and on.get("el") and on.get("face") in FACES_ON:
        out["on"] = {"el": on["el"], "face": on["face"]}
        return out
    rs = [[_p3(p) for p in r] for r in (e.get("rings") or [])
          if isinstance(r, list)]
    rs = [r for r in rs if len(r) >= 3 and all(p is not None for p in r)]
    if not rs or sum(len(r) for r in rs) > MAX_PTS:
        return None
    try:
        out.update(x=float(e["x"]), y=float(e["y"]),
                   z=min(max(float(e.get("z", 0.0)), -100.0), 500.0),
                   angle=float(e.get("angle", 0.0)))
    except (TypeError, ValueError, KeyError):
        return None
    out["rings"] = rs
    return out


def orphans(doc: dict) -> dict:
    """``doc`` without the LINKED panels whose element is gone (D6b: a
    slab / a wall deleted takes its panel with it — any way it went)."""
    st = doc.get("structure") or []
    if not any(e.get("type") == "panel" and e.get("on") for e in st):
        return doc
    have = {e.get("id") for e in st} | {
        w.get("id") for w in doc.get("walls") or ()}
    keep = [e for e in st if not (e.get("type") == "panel" and e.get("on")
                                  and e["on"].get("el") not in have)]
    return doc if len(keep) == len(st) else dict(doc, structure=keep)


def why_not(e: dict) -> str | None:
    if e.get("on"):
        return None
    rs = e.get("rings")
    if not isinstance(rs, list) or not rs or len(rs[0]) < 3:
        return WHY_SMALL
    return None


def thickness(e: dict) -> float:
    try:
        return min(max(float(e.get("t", T_DEFAULT)), T_MIN), T_MAX)
    except (TypeError, ValueError):
        return T_DEFAULT


def band(e: dict) -> tuple:
    """(c0, c1) across its plane: in the face's place — its front where
    the face was, its thickness behind —, or 1 mm in front of a face kept
    (a linked one lies on its element: kept)."""
    t = thickness(e)
    if e.get("keep") or e.get("on"):
        return KEEP_GAP, KEEP_GAP + t
    return -t, 0.0


# ---- in the model ------------------------------------------------------------------------
def world_rings(e: dict, z0: float = 0.0) -> list:
    """Its rings where it stands (its level's floor at ``z0``)."""
    ang = math.radians(float(e.get("angle", 0.0)))
    c, s = math.cos(ang), math.sin(ang)
    x, y = float(e["x"]), float(e["y"])
    zb = z0 + float(e.get("z", 0.0))
    return [[(x + p[0] * c - p[1] * s, y + p[0] * s + p[1] * c, zb + p[2])
             for p in r] for r in e.get("rings") or []]


def _polys(rings2d):
    """shapely polygons of the outline (its holes), each outer ring
    counter-clockwise, its holes clockwise."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    try:
        g = Polygon(rings2d[0], [r for r in rings2d[1:] if len(r) >= 3])
        g = g.buffer(0)
    except Exception:  # noqa: BLE001 — a broken outline: nothing
        return []
    return [orient(q, 1.0) for q in getattr(g, "geoms", [g])
            if q.geom_type == "Polygon" and not q.is_empty and q.area > 1e-6]


def plate(rings2d, P, out_dir, c0: float, c1: float, color=None) -> list:
    """A plain plate: the outline (its holes) from ``c0`` to ``c1`` — its
    two faces with their holes, a side on each edge."""
    out = []

    def turned(loop, want):
        nrm = _newell(loop)
        return list(reversed(loop)) if _dot(nrm, want) < 0 else loop

    def face(loop, holes=()):
        f = {"loop": loop, "holes": [list(h) for h in holes]}
        if color is not None:
            f["color"] = tuple(color)
        return f
    for q in _polys(rings2d):
        rings = [list(q.exterior.coords)[:-1]] + [
            list(r.coords)[:-1] for r in q.interiors]
        for c, want in ((c0, out_dir(0, 0, -1)), (c1, out_dir(0, 0, 1))):
            loop = turned([P(s, c, z) for s, z in rings[0]], want)
            holes = [turned([P(s, c, z) for s, z in r],
                            tuple(-w for w in want)) for r in rings[1:]]
            out.append(face(loop, holes))
        for r in rings:
            k = len(r)
            for i in range(k):
                a, b2 = r[i], r[(i + 1) % k]
                ds, dz = b2[0] - a[0], b2[1] - a[1]
                if abs(ds) + abs(dz) < 1e-9:
                    continue
                quad = [P(a[0], c0, a[1]), P(b2[0], c0, b2[1]),
                        P(b2[0], c1, b2[1]), P(a[0], c1, a[1])]
                out.append(face(turned(quad, out_dir(dz, -ds, 0))))
    return out


def faces(e: dict, z0: float = 0.0, rings=None) -> list:
    """Its faces: the pattern in a solid border (``patternels.slab_fill``
    in its plane — the pierced ceiling's own code), or a plain plate (no
    pattern; the Lite). ``rings``: its outline in the model when it is
    not its own (D6b: its element's)."""
    rw = rings if rings is not None else world_rings(e, z0)
    if not rw or len(rw[0]) < 3:
        return []
    b = basis(rw[0])
    if b is None:
        return []
    P, out_dir = plane(*b)
    r2 = flat2d(rw, b)
    c0, c1 = band(e)
    pat = e.get("pattern")
    if isinstance(pat, dict) and pat.get("id"):
        try:
            from . import patternels as PE
            from . import patterns as PT
            if PT.get(pat["id"]) is not None:
                got = PE.slab_fill(pat, [{"outer": r2[0], "holes": r2[1:]}],
                                   c0, c1, plane=(P, out_dir))
                if got:
                    return got
        except ImportError:             # (the Lite: no patterns)
            pass
    return plate(r2, P, out_dir, c0, c1)


def cut_shape(e: dict, faces: list, rings=None):
    """Its outline for cutting (P3 D6): its FRONT faces as built (the
    border and the pattern), flat in its own plane — a sloped panel's as
    the sheet is cut. A shapely (Multi)Polygon in metres; None: nothing.
    ``rings``: a linked one's (its element's top)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    rw = rings if rings is not None else world_rings(e, 0.0)
    if not rw or len(rw[0]) < 3:
        return None
    b = basis(rw[0])
    if b is None:
        return None
    o, _u, _v, n = b
    loops = [f for f in faces if isinstance(f, dict)
             and len(f.get("loop") or ()) >= 3]
    if not loops:
        return None

    def c(q):
        return _dot(_sub(q, o), n)
    top = max(max(c(q) for q in f["loop"]) for f in loops)
    polys = []
    for f in loops:
        if all(abs(c(q) - top) < 1e-5 for q in f["loop"]):
            r2 = flat2d([f["loop"]] + [h for h in f.get("holes") or ()
                                       if len(h) >= 3], b)
            try:
                polys.append(Polygon(r2[0], r2[1:]).buffer(0))
            except Exception:  # noqa: BLE001 — a sliver: left out
                continue
    return unary_union(polys) if polys else None


# ---- its numbers -------------------------------------------------------------------------
def area_of(rings) -> float:
    """The outline's area, m² (its holes taken off) — rings in 3D."""
    if not rings or len(rings[0]) < 3:
        return 0.0
    n = _unit(_newell(rings[0]))
    if n is None:
        return 0.0
    a = abs(_dot(_newell(rings[0]), n))
    for h in rings[1:]:
        if len(h) >= 3:
            a -= abs(_dot(_newell(h), n))
    return max(a, 0.0)


def area(e: dict) -> float:
    return area_of(e.get("rings") or [])


def slope(rings) -> float:
    """Its slope, degrees: 0 lying flat, 90 standing."""
    n = _unit(_newell(rings[0])) if rings and len(rings[0]) >= 3 else None
    return 0.0 if n is None else round(math.degrees(math.acos(
        min(abs(n[2]), 1.0))), 1)
