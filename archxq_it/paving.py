# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""PAVING ON THE TERRAIN — Surroundings ▸ Paving (PLANO_PAVIMENTOS.md, his
OK 26/11/2026: «pode construir»). A path, a sidewalk round the house, a
deck, gravel, a flower bed — drawn on the plot, the way the floor has its
zones (the room separators).

A paving is NOT a piece laid on the grass (coplanar faces flicker; a gap
over it breaks the exact measure): its outline goes into the terrain's own
arrangement (``terrain.build``), as an excavation's does — its region IS the
ground there, with its own material, following the slope exactly. Raised
(a deck, a kerbed walk) or sunken (a bed): that region up / down by ``h``,
an edge face where it meets the ground. Pure — no Qt here.

A paving (``doc["pavings"]``):
    {"id", "name", "card" (CARDS), "how": "shape" | "path" | "around",
     "pts": [[x, y]…]   shape: its outline (CCW) · path: its axis
     "closed": bool     a path that closes (a ring round a bed)
     "w": m             a path's width / the sidewalk's round the house
     "at": [x, y]       «around»: a point inside the building it goes round
     "h": m             over (+) / under (−) the ground; 0 = flush
     "uid"}
Where pavings overlap, the LAST drawn lies on top; an excavation opens
through any of them; on a fill a paving follows the fill's top.
"""
from __future__ import annotations

import math
import uuid

#: the cards (the library's): key, label, texture, colour (the Lite), h
CARDS = (
    {"key": "concrete", "label": "Concrete",
     "tex": "floor/paving_concrete.png", "color": (0.72, 0.72, 0.70),
     "tip": "Concrete slabs — a sidewalk round the house, a path, a yard"},
    {"key": "pavers", "label": "Pavers",
     "tex": "floor/floor_pavers.png", "color": (0.62, 0.45, 0.38),
     "tip": "Interlocking pavers — drives, sidewalks, a patio"},
    {"key": "stone", "label": "Stone path",
     "tex": "floor/paving_stone.jpg", "color": (0.60, 0.58, 0.55),
     "tip": "Cut stone paving — a garden path, a terrace"},
    {"key": "flags", "label": "Flagstones",
     "tex": "floor/stoneway_tiles.jpg", "color": (0.66, 0.62, 0.55),
     "tip": "Irregular flagstones — a rustic path, a patio"},
    {"key": "cobble", "label": "Cobblestone",
     "tex": "stone/stone_cobble.png", "color": (0.50, 0.50, 0.50),
     "tip": "Cobbles — a drive, an old street, a courtyard"},
    {"key": "gravel", "label": "Gravel",
     "tex": "ground/gravel.png", "color": (0.70, 0.68, 0.62),
     "tip": "Loose gravel — a drive, a parking, round the plants"},
    {"key": "pebbles", "label": "Pebbles",
     "tex": "floor/pebbles.jpg", "color": (0.66, 0.63, 0.58),
     "tip": "River pebbles — a dry bed, a border, a Japanese garden"},
    {"key": "deck", "label": "Wood deck",
     "tex": "wood/wood_planks_light.png", "color": (0.62, 0.46, 0.30),
     "h": 0.15,
     "tip": "Timber decking, 15 cm over the ground — round a pool, a "
            "porch"},
    {"key": "asphalt", "label": "Asphalt",
     "tex": "floor/dark_asphalt.jpg", "color": (0.22, 0.22, 0.23),
     "tip": "Asphalt — a parking, a drive"},
    {"key": "soil", "label": "Soil",
     "tex": "floor/soil.jpg", "color": (0.42, 0.32, 0.22),
     "tip": "Bare soil — a vegetable garden, a bed to plant"},
    {"key": "flowers", "label": "Flower bed",
     "tex": "floor/field_of_daisies.jpg", "color": (0.45, 0.62, 0.30),
     "tip": "Flowers in the grass — a bed, a meadow"},
    {"key": "sand", "label": "Sand",
     "tex": "floor/sandy_soil.jpg", "color": (0.86, 0.78, 0.60),
     "tip": "Sand — a playground, a beach garden"},
)
BY_KEY = {c["key"]: c for c in CARDS}
DEFAULT_CARD = "concrete"

HOWS = ("shape", "path", "around")
#: the library's «How» (the tool): (value, label, icon of icons.py)
HOW_CHOICES = (("rect", "Rectangle", "rectangle"),
               ("rect_c", "Rectangle from centre", "rectangle_center"),
               ("rect_r", "Rotated rectangle", "rotated_rect"),
               ("poly", "Point by point", "geopath"),
               ("circle", "Circle", "circle"),
               ("path", "Path (by its axis)", "pave_path"),
               ("around", "Around the house", "pave_around"))
PATH_W = 1.20            # m: a new path's width (his plan's)
AROUND_W = 1.00          # m: the sidewalk round the house
W_MIN, W_MAX = 0.20, 20.0
H_MIN, H_MAX = -0.50, 1.00
#: «around»: the sidewalk runs this far UNDER the walls — a raised one's edge
#: stands inside the wall, never in the plane of its face (that flickers —
#: the hidden part gives way, his rule 2026-10-10); never seen, never counted
UNDER_WALL = 0.03
#: the plot's sides: a paving stops this short of them (1 mm — no sliver
#: between a side and a paving's edge along it; never seen)
PLOT_GAP = 0.001
MIN_AREA = 0.01          # m²: a piece smaller is dropped
ROUND_SEGS = 6           # a path's round corner: segments per quarter
#: the tool's options (ui.paving_opts — here: the Lite reads them too)
DEFAULT_OPTS = {"card": DEFAULT_CARD, "how": "rect", "h": 0.0,
                "w": PATH_W, "wa": AROUND_W}


def how_of(rec: dict) -> str:
    """The library's «How» a paving was made with (its record's)."""
    return {"path": "path", "around": "around"}.get(rec.get("how"), "poly")


def card(key) -> dict:
    return BY_KEY.get(key) or BY_KEY[DEFAULT_CARD]


def card_h(key) -> float:
    return float(card(key).get("h", 0.0))


def mats(rec: dict, textures: bool) -> dict:
    """{part: ref} the paving wears with nothing chosen — its card's
    texture (the Pro), or its colour (the Lite)."""
    c = card(rec.get("card"))
    ref = {"lib": c["tex"]} if textures else \
        {"color": list(c["color"]), "name": c["label"]}
    return {"top": ref, "side": ref}


# ---- the record ------------------------------------------------------------------
def _f(v, lo, hi, dflt) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return dflt
    if math.isnan(x):
        return dflt
    return min(max(x, lo), hi)


def _pts(raw) -> list:
    out = []
    for p in raw or ():
        try:
            out.append([float(p[0]), float(p[1])])
        except (TypeError, ValueError, IndexError):
            return []
    return out


def clean(raw) -> list[dict]:
    """The pavings, whatever the file holds."""
    out, ids = [], set()
    for d in raw if isinstance(raw, list) else []:
        if not isinstance(d, dict):
            continue
        how = d.get("how") if d.get("how") in HOWS else "shape"
        pts = _pts(d.get("pts"))
        if how == "shape" and len(pts) < 3 or how == "path" and len(pts) < 2:
            continue
        pid = str(d.get("id") or "") or uuid.uuid4().hex[:8]
        while pid in ids:
            pid = uuid.uuid4().hex[:8]
        ids.add(pid)
        rec = {"id": pid, "how": how,
               "name": str(d.get("name") or f"Paving {len(out) + 1}"),
               "card": d.get("card") if d.get("card") in BY_KEY
               else DEFAULT_CARD,
               "pts": pts,
               "h": round(_f(d.get("h"), H_MIN, H_MAX, 0.0), 3),
               "uid": str(d.get("uid") or "")}
        if how == "path":
            rec["closed"] = bool(d.get("closed"))
        if how in ("path", "around"):
            rec["w"] = round(_f(d.get("w"), W_MIN, W_MAX,
                                PATH_W if how == "path" else AROUND_W), 3)
        if how == "around":
            at = _pts([d.get("at")]) if d.get("at") is not None else []
            rec["at"] = at[0] if at else None
        out.append(rec)
    return out


def new(pavings: list, how: str, pts, opts: dict, at=None) -> dict:
    """A new paving of the card in ``opts`` — named after its card («Gravel
    2»), with ``opts``' height and width."""
    c = card(opts.get("card"))
    names = {p.get("name") for p in pavings}
    k = 1
    while f"{c['label']} {k}" in names:
        k += 1
    rec = {"id": uuid.uuid4().hex[:8], "how": how,
           "name": f"{c['label']} {k}", "card": c["key"],
           "pts": [[round(float(p[0]), 4), round(float(p[1]), 4)]
                   for p in pts or ()],
           "h": round(_f(opts.get("h"), H_MIN, H_MAX, 0.0), 3), "uid": ""}
    if how == "path":
        rec["closed"] = bool(opts.get("closed"))
        rec["w"] = round(_f(opts.get("w"), W_MIN, W_MAX, PATH_W), 3)
    if how == "around":
        rec["w"] = round(_f(opts.get("wa"), W_MIN, W_MAX, AROUND_W), 3)
        rec["at"] = [round(float(at[0]), 4), round(float(at[1]), 4)] \
            if at is not None else None
    return clean([rec])[0] if clean([rec]) else rec


# ---- the building it goes round --------------------------------------------------
def ground_level(doc: dict) -> str | None:
    return next((lv["id"] for lv in doc.get("levels") or ()
                 if lv.get("kind") == "ground"), None)


def footprints(doc: dict) -> list:
    """The buildings on the ground: each outline closed round by the ground
    level's walls (its rooms filled), as shapely polygons — biggest first."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from . import walls as W
    lid = ground_level(doc)
    ws = [w for w in doc.get("walls") or () if w.get("level") == lid]
    if not ws:
        return []
    try:
        plan = W.plan(ws)
    except Exception:  # noqa: BLE001 — walls that can't be read: none
        return []
    polys = []
    for pieces in plan.values():
        for pc in pieces:
            try:
                p = Polygon([tuple(q[:2]) for q in pc["outer"]],
                            [[tuple(q[:2]) for q in h]
                             for h in pc.get("holes") or ()])
                if not p.is_valid:
                    p = p.buffer(0)
                if not p.is_empty:
                    polys.append(p)
            except Exception:  # noqa: BLE001 — one piece left out
                continue
    if not polys:
        return []
    u = unary_union(polys)
    out = [Polygon(g.exterior) for g in _polys(u)]
    return sorted((g for g in out if g.area > MIN_AREA),
                  key=lambda g: -g.area)


def footprint_at(doc: dict, at) -> object | None:
    """The building «around» goes round: the one ``at`` lies in — else the
    nearest (its walls moved a little), else the biggest."""
    fs = footprints(doc)
    if not fs:
        return None
    if at is None:
        return fs[0]
    from shapely.geometry import Point
    q = Point(at[0], at[1])
    inside = [f for f in fs if f.contains(q)]
    if inside:
        return inside[0]
    return min(fs, key=lambda f: f.distance(q))


# ---- its geometry ----------------------------------------------------------------
def _polys(g) -> list:
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if hasattr(g, "geoms"):
        out = []
        for x in g.geoms:
            out += _polys(x)
        return out
    return []


def nominal(rec: dict, doc: dict):
    """The paving as drawn (shapely), before the plot cuts it: a shape's
    outline, a path's band, the sidewalk round the house — None: none."""
    from shapely.geometry import LinearRing, LineString, Polygon
    how = rec.get("how", "shape")
    pts = [tuple(p[:2]) for p in rec.get("pts") or ()]
    try:
        if how == "shape":
            if len(pts) < 3:
                return None
            g = Polygon(pts)
            return g if g.is_valid else g.buffer(0)
        if how == "path":
            if len(pts) < 2:
                return None
            w = float(rec.get("w", PATH_W))
            line = LinearRing(pts) if rec.get("closed") and len(pts) >= 3 \
                else LineString(pts)
            # its corners round (his plan: «as curvas saem com raio»), its
            # ends square
            return line.buffer(w / 2, quad_segs=ROUND_SEGS, cap_style="flat",
                               join_style="round")
        if how == "around":
            f = footprint_at(doc, rec.get("at"))
            if f is None:
                return None
            w = float(rec.get("w", AROUND_W))
            return f.buffer(w, join_style="mitre").difference(f)
    except Exception:  # noqa: BLE001 — a drawing that can't be made: none
        return None
    return None


def _built(rec: dict, doc: dict):
    """What is built: ``nominal`` — round the house reaching UNDER_WALL
    under the walls — inside the plot."""
    g = nominal(rec, doc)
    if g is None or g.is_empty:
        return None
    if rec.get("how") == "around":
        f = footprint_at(doc, rec.get("at"))
        if f is not None:
            w = float(rec.get("w", AROUND_W))
            g = f.buffer(w, join_style="mitre").difference(
                f.buffer(-UNDER_WALL, join_style="mitre"))
    plot = (doc.get("plot") or {}).get("corners")
    if not plot or len(plot) < 3:
        return None
    from shapely.geometry import Polygon
    area = Polygon([tuple(p[:2]) for p in plot])
    if not area.is_valid:
        area = area.buffer(0)
    return g.intersection(area.buffer(-PLOT_GAP, join_style="mitre"))


def _loop(coords) -> list:
    pts = [(round(x, 5), round(y, 5)) for x, y in list(coords)[:-1]]
    out = []
    for p in pts:                                  # (no repeated point)
        if not out or math.dist(out[-1], p) > 1e-5:
            out.append(p)
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 1e-5:
        out.pop()
    return out


def _ccw(loop) -> list:
    a = sum(loop[i][0] * loop[(i + 1) % len(loop)][1]
            - loop[(i + 1) % len(loop)][0] * loop[i][1]
            for i in range(len(loop)))
    return loop if a > 0 else list(reversed(loop))


def pieces(rec: dict, doc: dict) -> list:
    """[(outer, [holes])] in plan — what ``terrain.build`` cuts into the
    ground for this paving; [] when nothing of it is in the plot."""
    g = _built(rec, doc)
    out = []
    for p in _polys(g):
        if p.area < MIN_AREA:
            continue
        outer = _loop(p.exterior.coords)
        if len(outer) < 3:
            continue
        holes = [h for h in (_loop(i.coords) for i in p.interiors)
                 if len(h) >= 3]
        out.append((_ccw(outer), holes))
    return out


def area(rec: dict, doc: dict) -> float:
    """m² seen — in the plot, never the strip under the walls."""
    g = nominal(rec, doc)
    plot = (doc.get("plot") or {}).get("corners")
    if g is None or not plot:
        return 0.0
    from shapely.geometry import Polygon
    try:
        return float(g.intersection(Polygon([tuple(p[:2])
                                             for p in plot])).area)
    except Exception:  # noqa: BLE001
        return 0.0


def seen_areas(doc: dict) -> dict:
    """{id: m² seen} — each paving's area in the plot less what the ones
    drawn after it cover (the quantities: never counted twice)."""
    plot = (doc.get("plot") or {}).get("corners")
    if not plot:
        return {}
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    try:
        pg = Polygon([tuple(p[:2]) for p in plot])
    except Exception:  # noqa: BLE001
        return {}
    out, above = {}, None
    for rec in reversed(doc.get("pavings") or []):
        g = nominal(rec, doc)
        if g is None or g.is_empty:
            out[rec["id"]] = 0.0
            continue
        try:
            g = g.intersection(pg)
            seen = g if above is None else g.difference(above)
            out[rec["id"]] = float(seen.area)
            above = g if above is None else unary_union([above, g])
        except Exception:  # noqa: BLE001
            out[rec["id"]] = 0.0
    return out


def built_all(doc: dict) -> list:
    """[(paving, pieces)] — in the order drawn (the last on top), each with
    something in the plot."""
    out = []
    for rec in doc.get("pavings") or ():
        ps = pieces(rec, doc)
        if ps:
            out.append((rec, ps))
    return out


def inside(ps: list, p) -> bool:
    """``p`` in one of the pieces (in an outer, not in its holes)."""
    from .plotgeo import inside_polygon
    for outer, holes in ps:
        if inside_polygon(p, outer) and not any(inside_polygon(p, h)
                                                for h in holes):
            return True
    return False


def why_not(rec: dict, doc: dict) -> str | None:
    """Why it can't be made — None: it can."""
    if not (doc.get("plot") or {}).get("corners"):
        return "No plot yet — a paving is drawn on the plot"
    if rec.get("how") == "around" and not footprints(doc):
        return ("No walls on the ground floor yet — «Around the house» goes "
                "round them")
    g = nominal(rec, doc)
    if g is None or g.is_empty or g.area < MIN_AREA:
        return "Too small for a paving"
    if not pieces(rec, doc):
        return "Outside the plot — draw it on the plot"
    return None


def outlines(rec: dict, doc: dict) -> list:
    """[(points, closed)] of what it will be (its preview, its ghost)."""
    out = []
    for outer, holes in pieces(rec, doc):
        out.append((outer, True))
        out += [(h, True) for h in holes]
    return out


# ---- its grips (grips.py) ----------------------------------------------------------
def grip_points(rec: dict) -> list:
    """[(key, (x, y))]: a shape's corners, a path's points — «around»
    follows the walls (none)."""
    if rec.get("how") == "around":
        return []
    return [(f"v{i}", (p[0], p[1])) for i, p in enumerate(rec.get("pts")
                                                         or ())]


def moved(rec: dict, key: str, v) -> tuple:
    """(the paving with corner / point ``key`` moved by ``v`` = (dx, dy),
    why not or None)."""
    if not key.startswith("v") or not key[1:].isdigit():
        return None, "Not a corner"
    i = int(key[1:])
    pts = [list(p) for p in rec.get("pts") or ()]
    if i >= len(pts):
        return None, "Gone"
    pts[i] = [round(pts[i][0] + float(v[0]), 4),
              round(pts[i][1] + float(v[1]), 4)]
    new = dict(rec, pts=pts)
    if rec.get("how") == "shape":
        from shapely.geometry import Polygon
        try:
            if not Polygon(pts).is_valid:
                return None, "The sides would cross"
        except Exception:  # noqa: BLE001
            return None, "Not an outline"
    return new, None
