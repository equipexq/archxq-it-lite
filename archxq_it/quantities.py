# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""QUANTITIES — the building's take-off, to a CSV a spreadsheet opens (0.15.0,
D1 — PLANO_0150.md: «the natural pair of your own wall types»).

One row per item and level, then the item's total over every level («All
levels») — a table to filter or pivot:

    Category · Item · Level · Count · Length · Area · Volume

    Walls          by YOUR type (its name), else «Wall 20 cm» / «Curtain
                   wall»: length (its drawn line), area (one face, the
                   openings taken out), volume (its joined plan × height,
                   the openings taken out — a corner counted once)
    Wall layers    a type's / a wall's layers, each: area, volume (the
                   stone, the brick, the plaster to order)
    Wall framing   a light-framed core (framing.py): its studs (count, the
                   short ones too), plates / sills / headers (length), the
                   insulation between (volume)
    Doors / Windows / Voids   by kind and size: count, area
    Slabs          by YOUR type, else thickness (Ceiling, Block apart):
                   area (holes out), volume
    Slab layers    a layered slab's layers, each: area (the finishes on
                   top between the walls), volume (the screed to order)
    Floors         each room's floor on a layered slab, by room and its
                   material: area — Floor finishes: by material
    Columns, Beams, Footings   by section: count, length, volume
    Roofs          by kind: the roof's covered area (its top faces, as
                   built — slopes, hips, overhangs)
    Low walls, Grids           by kind: length, area (a grid in an
                               Opening: the opening's)
    Streets        asphalt and sidewalks: area; curbs: length
    Paving         by card (concrete, gravel, a deck…): the area seen
    Stairs, Ramps  count
    Curtains, Blinds   by model and size (as built: its track, its drop):
                   count, its track's length, the area it covers closed;
                   a curtain's fabric apart (its cloths at their fullness)
    Rooms          area
    Excavations    volume of earth (fills: brought in)

In the document's units (metres; a feet / inches document: ft, ft², ft³).
The items' words are the Library cards' (``type_label``), in ArchXQ's
language; the file's separators are the spreadsheet's there.
"""
from __future__ import annotations

import csv
import math

from . import framing as FR
from . import model
from . import structure as S
from . import walls as W
from .i18n import N_, tr

#: the categories, in the file's order (their words translated as written)
CATEGORIES = (N_("Walls"), N_("Wall layers"), N_("Wall framing"),
              # a grid wall's glass, panels and what opens (gridwall.py)
              N_("Grid walls"),
              N_("Doors"), N_("Windows"),
              N_("Voids"), N_("Slabs"), N_("Slab layers"),
              N_("Floor framing"), N_("Floors"),
              N_("Floor finishes"), N_("Columns"), N_("Beams"),
              N_("Footings"), N_("Roofs"), N_("Roof layers"),
              N_("Roof framing"),
              # a glass roof's glass, panels and bars (roofglass.py — R2)
              N_("Roof glazing"),
              # its openings and roof windows (roofcut.py — R1)
              N_("Roof openings"),
              # its gutters and downpipes (roofdrain.py — R6)
              N_("Roof drainage"),
              # its chimneys (roofchim.py — R5 lot 2)
              N_("Chimneys"),
              # its dormers (roofdormer.py — R5 lot 3)
              N_("Dormers"),
              # its solar panels (roofsolar.py — R7 lot 1)
              N_("Solar panels"),
              # canopies, awnings, pergolas (canopy.py — R4)
              N_("Canopies"), N_("Low walls"),
              N_("Grids"), N_("Stairs"), N_("Ramps"), N_("Streets"),
              # pavings on the plot, by card (paving.py — 26/11/2026)
              N_("Paving"),
              # pieces adopted as they are (shaped.py — F3c)
              N_("Adopted pieces"),
              # «Pattern panels» (patternface.py — P3 D6, 30/11/2026)
              N_("Pattern panels"),
              # Interior ▸ curtains and blinds (interior.py — C5, 18/12/2026)
              N_("Curtains"), N_("Blinds"),
              # Interior ▸ designed ceilings (ceilings.py — F5, 21/12/2026)
              N_("Ceilings"),
              N_("Rooms"), N_("Excavations"))
#: a designed ceiling's rows (ceilings.quantities)
_CEIL_WORDS = (N_("Ceiling steps"), N_("Inlaid strips"), N_("LED strip"),
               N_("Spots"), N_("Rosettes"), N_("Curtain pocket"))
_WORDS = (N_("Curtain wall"), N_("Wall"), N_("Slab"), N_("Ceiling"),
          N_("Block"), N_("Column"), N_("Round column"), N_("Beam"),
          N_("Pad footing"), N_("Strip footing"), N_("Fill"),
          N_("Shaped column"), N_("Shaped pad footing"), N_("corners"),
          N_("tube"), N_("narrows to"), N_("(entasis)"),
          N_("Asphalt"), N_("Sidewalk"), N_("Curb"),
          N_("All levels"), N_("Category"), N_("Item"), N_("Level"),
          N_("Count"), N_("Length"), N_("Area"), N_("Volume"),
          N_("Plain"),
          # a raised floor's (#32, 01/12/2026)
          N_("Foundation wall"),
          # a curtain's cloth to order (C5)
          N_("Fabric"))
FT = 0.3048


def _area(loop) -> float:
    n = len(loop)
    return abs(sum(loop[i][0] * loop[(i + 1) % n][1]
                   - loop[(i + 1) % n][0] * loop[i][1] for i in range(n))) / 2


def _piece_area(pc) -> float:
    return _area(pc["outer"]) - sum(_area(h) for h in pc.get("holes") or [])


def _panel_on_area(doc: dict, e: dict) -> float:
    """A LINKED «Pattern panel»'s area (P3 D6b): its element's top — a
    slab's outline, a wall's plan."""
    eid = (e.get("on") or {}).get("el")
    s = next((x for x in doc.get("structure") or ()
              if x.get("id") == eid), None)
    if s is not None:
        return max(_area(s.get("corners") or [])
                   - sum(_area(h) for h in s.get("holes") or ()
                         if len(h) >= 3), 0.0)
    w = next((x for x in doc.get("walls") or () if x.get("id") == eid),
             None)
    if w is None:
        return 0.0
    try:
        return sum(_piece_area(pc) for pc in W.plan([w]).get(eid, ()))
    except Exception:  # noqa: BLE001 — none counted
        return 0.0


def _cm(v: float) -> str:
    v = round(float(v) * 100, 1)
    return f"{v:g} cm"


def _m(v: float) -> str:
    return f"{float(v):.2f}"


def type_label(element: str, rec: dict) -> str:
    """The Library card an element's record answers to, by its words
    («Glass sliding», «Low wall + railing», «Mansard»…) in the language —
    else its raw kind."""
    try:
        from . import library as LB
        shelf = LB.CATALOG[element]
        key = LB.current_type(shelf, rec)
        for t in shelf.types:
            if t.key == key:
                return tr(t.label)
    except Exception:  # noqa: BLE001
        pass
    return tr(str(rec.get("kind") or rec.get("op") or "").capitalize())


def _crown_name(key: str) -> str:
    """A crown moulding's name, from the mouldings' library (the Lite has
    none: its key)."""
    try:
        from . import mouldings as MO
        for k, _fam, label, *_r in MO.TABLE:
            if k == key:
                return tr(label)
    except ImportError:
        pass
    return key


def _ceiling_rows(s, e: dict, doc: dict, info: dict, lid: str) -> None:
    """A designed ceiling (PLANO_FORROS §7): its area by model, its steps'
    faces, crowns by profile, strips, LED, spots, rosettes, pocket."""
    from . import ceilings as CE
    try:
        spec = CE.spec_at(e, doc, info)
        q = CE.quantities(spec) if spec is not None else None
    except Exception:  # noqa: BLE001 — that one left out, not the list
        q = None
    if q is None:
        return
    item = type_label("fceiling", e)
    s.add("Ceilings", item, lid, 1, 0.0, q["area"], 0.0)
    for key, name in (("risers", "Ceiling steps"),
                      ("inlays", "Inlaid strips"), ("led", "LED strip"),
                      ("pocket", "Curtain pocket")):
        if q[key] > 0:
            s.add("Ceilings", tr(name), lid, 0, q[key], 0.0, 0.0)
    for key, m in sorted(q["crowns"].items()):
        if m > 0:
            s.add("Ceilings", _crown_name(key), lid, 0, m, 0.0, 0.0)
    if q["spots"]:
        s.add("Ceilings", tr("Spots"), lid, q["spots"], 0.0, 0.0, 0.0)
    if q["roses"]:
        s.add("Ceilings", tr("Rosettes"), lid, q["roses"], 0.0, 0.0, 0.0)


class _Sum:
    """Rows summed by (category, item, level)."""

    def __init__(self) -> None:
        self.rows: dict = {}
        #: a solar panel row's watts each (R7): its kWp on its name
        self.watts: dict = {}

    def add(self, cat, item, level, n=0, length=0.0, area=0.0, vol=0.0):
        k = (cat, item, level)
        r = self.rows.setdefault(k, [0, 0.0, 0.0, 0.0])
        r[0] += n
        r[1] += length
        r[2] += area
        r[3] += vol


def _pattern_q(w: dict, pcs, holes, z0: float, b: float,
               top: float) -> dict | None:
    """A wall's pattern for the quantities: its area (the pierced cells /
    the screen's region), its solid (the material left), its thickness —
    None: none (or the Lite, which has no patterns)."""
    if not w.get("pattern"):
        return None
    try:
        from . import patterns as PT
        from . import patternwall as PW
    except ImportError:
        return None
    p = PW.of(w)
    if p is None or PW.fits(w):
        return None
    try:
        f = PW.summary(w, pcs, z0, b, top, ops=holes)
    except Exception:  # noqa: BLE001 — the wall as a plain one then
        return None
    if not f or f["area"] <= 0:
        return None
    pat = PT.get(p["id"])
    over = p.get("mode") == "over"
    return {"mode": p.get("mode", "pierce"), "area": f["area"],
            "solid": f["solid"],
            "t": float(p.get("depth", PW.DEPTH)) if over else float(w["t"]),
            "item": f"{tr(pat['name'])} · "
                    + (tr("Over the face") if over else tr("Pierce the wall"))}


def take_off(doc: dict, elevations=model.elevations, volumes=None) -> list:
    """[{"cat", "item", "level", "n", "length", "area", "volume"}] in
    METRES — per level, then each item's «All levels» total.
    ``volumes``: {dig id: m³} (compat.dig_volumes — IngeTrazo's), else
    each excavation's own."""
    # (a framed wall at a pitched roof's gable end: counted up to the roof,
    # as it is built — structure.roof_tops)
    doc = S.with_roof_tops(doc, elevations)
    info = S.levels_info(doc, elevations)
    names = {lv["id"]: lv["name"] for lv in doc["levels"]}
    order = [lv["id"] for lv in doc["levels"]]
    types = {t["id"]: t for t in doc.get("wall_types") or []}
    s = _Sum()
    walls = doc.get("walls") or []
    ops = doc.get("openings") or []
    # a corner window: its two parts, each taken off its own wall
    from . import cornerwin as CW
    holed = CW.split(walls, ops)

    # ---- grid walls: the light (glass), the panels, the ventilation (what
    # opens) — a building code asks for the first and the last
    for w, pcs, z0, b, top, gops, ctx in S.grid_reads(doc, elevations):
        from . import gridwall as GX
        ar = GX.areas(w, pcs, z0, b, top, gops, ctx)
        for key, word in (("glass", N_("Glass")), ("panel", N_("Opaque panels")),
                          ("opening", N_("Opens (ventilation)"))):
            if ar[key] > 0:
                s.add("Grid walls", f"{tr('Grid wall')} · {tr(word)}",
                      w["level"], 0, 0.0, ar[key], 0.0)

    # ---- walls (and their layers) ------------------------------------------------
    for lid in order:
        if lid not in info:
            continue
        li = info[lid]
        mine = [w for w in walls if w["level"] == lid]
        if not mine:
            continue
        plans = W.plan(mine)
        fix = S.frame_marks(doc, lid, mine, plans)   # (T / beam studs, 4a)
        for w in mine:
            pcs = plans.get(w["id"])
            if not pcs:
                continue
            if w["id"] in fix:
                w = dict(w, _fix=fix[w["id"]])
            b = li["z0"] + float(w.get("base", 0.0))
            top = li["under"] if w.get("height", "level") == "level" \
                else li["z0"] + float(w["height"])
            h = top - b
            if W.top_of(w) is not None:      # its own top: its mean height
                h = li["z0"] + W.top_mean(w) - b
            if h < 0.01:
                continue
            t = float(w["t"])
            L = W.drawn(w).L
            holes = [f for f in (S.fitted(o, w, holed, top - li["z0"])
                                 for o in holed if o["wall"] == w["id"])
                     if f is not None]
            a_ops = sum(float(o["w"]) * float(o["h"]) for o in holes)
            area = max(L * h - a_ops, 0.0)
            vol = max(sum(_piece_area(p) for p in pcs) * h - a_ops * t, 0.0)
            shp = S.shape_now(w)
            if shp is not None:
                # its SHAPE (F2): its front's exact area (arcs as arcs)
                from . import wallshape as WS
                A = WS.area_exact(shp)
                area = max(A - a_ops, 0.0)
                vol = max(sum(_piece_area(p) for p in pcs) / max(L, 1e-9)
                          * A - a_ops * t, 0.0)
            ty = types.get(str(w.get("type") or ""))
            if w.get("cw"):
                item = tr("Curtain wall")
            elif w.get("gw"):                # (gridwall.py — the Pro)
                item = tr("Grid wall")
            elif ty is not None:
                item = ty["name"]
            else:
                item = f"{tr('Wall')} {_cm(t)}"
            # its PATTERN (patternwall.py — Pro): the pierced area is not
            # the wall's — the pattern's own line (a screen over the face:
            # the wall whole, the screen apart)
            pat = _pattern_q(w, pcs, holes, li["z0"], b, top)
            if pat is not None and pat["mode"] == "pierce":
                area = max(area - pat["area"], 0.0)
                vol = max(vol - pat["area"] * t, 0.0)
            s.add("Walls", item, lid, 1, L, area, vol)
            if pat is not None:
                s.add("Patterns", pat["item"], lid, 0, 0.0, pat["area"],
                      pat["solid"] * pat["t"])
            layers = W.layers_of(w)
            if len(layers) > 1 and not w.get("cw"):
                for la in layers:
                    k = float(la["t"]) / t if t > 0 else 0.0
                    name = tr(la.get("name") or la.get("role", ""))
                    s.add("Wall layers", f"{item} · {name} {_cm(la['t'])}",
                          lid, 0, 0.0, area, vol * k)
            fr = FR.count(w, pcs, holes, li["z0"], b, top)
            if fr is not None:               # a light-framed core
                s.add("Wall framing", f"{item} · {tr('Studs')}", lid,
                      fr["studs"], 0.0, 0.0, 0.0)
                s.add("Wall framing",
                      f"{item} · {tr('Plates and sills')}", lid,
                      0, fr["plates"], 0.0, 0.0)
                for h, m in fr["headers"].items():   # by depth (its span)
                    s.add("Wall framing",
                          f"{item} · {tr('Header')} {_cm(h)}", lid,
                          0, m, 0.0, 0.0)
                if fr.get("blocking", 0) > 0:        # (tall walls, 4b)
                    s.add("Wall framing", f"{item} · {tr('Blocking')}",
                          lid, 0, fr["blocking"], 0.0, 0.0)
                if fr["fill"] > 0:
                    s.add("Wall framing", f"{item} · {tr('Insulation')}",
                          lid, 0, 0.0, 0.0, fr["fill"])

    # ---- openings -------------------------------------------------------------------
    by_wall = {w["id"]: w for w in walls}
    for o in ops:
        w = by_wall.get(o["wall"])
        if w is None:
            continue
        cat = {"door": "Doors", "window": "Windows"}.get(o["kind"], "Voids")
        label = type_label(o["kind"], o) + " " \
            if o["kind"] in ("door", "window") else ""
        item = f"{label}{_m(o['w'])} × {_m(o['h'])}"
        area = float(o["w"]) * float(o["h"])
        two = CW.sizes(walls, o)
        if two is not None:          # a corner window: both parts, outside
            item = f"{label}{_m(two[0])} + {_m(two[1])} × {_m(o['h'])}"
            area = (two[0] + two[1]) * float(o["h"])
        s.add(cat, item, w["level"], 1, 0.0, area, 0.0)

    # ---- structure -------------------------------------------------------------------
    built_roofs = {}
    roofs = [e for e in doc.get("structure") or [] if e["type"] == "roof"
             and S.why_not(e) is None]
    if roofs:
        try:
            built_roofs = {e["id"]: e["faces"] for e in S.build(
                doc, elevations, only={r["id"] for r in roofs})}
        except Exception:  # noqa: BLE001 — the roofs' plan then
            built_roofs = {}
    slab_types = {t["id"]: t for t in doc.get("slab_types") or []}
    streets = {}                 # {id: (asphalt, sidewalk, curb)} (Pro)
    try:
        from . import streets as SR
        for lid in info:
            mine = [e for e in doc.get("structure") or []
                    if e["type"] == "street" and e["level"] == lid]
            if mine:
                streets.update(SR.measures(mine, doc.get("plot")))
    except Exception:  # noqa: BLE001 — the Lite, or none measured
        streets = {}
    feet: dict = {}

    def walls_of(lid):
        """The level's walls in plan (``S.walls_footprint``), once."""
        if lid not in feet:
            mine = [w for w in walls if w["level"] == lid]
            feet[lid] = S.walls_footprint(W.plan(mine)) if mine else None
        return feet[lid]
    # a RAISED floor's foundation walls (#32 — as built: the wall's plan,
    # from the ground to its foot), with the footings
    try:
        fdn = S.foundations_of(doc, elevations)
    except Exception:  # noqa: BLE001 — none counted, never broken
        fdn = {}
    wby = {w["id"]: w for w in walls}
    for wid, (lid, bot, top, pcs) in fdn.items():
        a = sum(_piece_area(pc) for pc in pcs)
        t = float(wby[wid].get("t", 0.0) or 0.0) if wid in wby else 0.0
        if a <= 0 or t <= 0:
            continue
        s.add("Footings", f"{tr('Foundation wall')} {_cm(t)}", lid, 1,
              a / t, 0.0, a * (top - bot))
    for e in doc.get("structure") or []:
        if S.why_not(e) is not None or e["level"] not in info:
            continue
        lid, li, typ = e["level"], info[e["level"]], e["type"]
        if typ == "slab":
            # with arcs / rounded corners: the exact area (curved.py, F1)
            from . import curved
            a = curved.slab_area(e) - curved.holes_area(e)
            t = float(e["t"])
            if e.get("ceiling"):
                s.add("Slabs", tr("Ceiling"), lid, 1, 0.0, a, a * t)
            elif e.get("block"):
                s.add("Slabs", tr("Block"), lid, 1, 0.0, a, a * t)
            else:
                ty = slab_types.get(str(e.get("stype") or ""))
                item = ty["name"] if ty is not None \
                    else f"{tr('Slab')} {_cm(t)}"
                s.add("Slabs", item, lid, 1, 0.0, a, a * t)
                if len(S.slab_layers(e)) > 1:
                    _slab_layers(s, doc, e, item, a, walls_of(lid))
                fc = S.slab_count(e)
                if fc:
                    # its joists (PLANO_PISOS_BARROTES D9): how many and
                    # their metres, the rim, doubled round the openings
                    s.add("Floor framing", f"{item} · {tr('Joists')} "
                          f"{_cm(fc['depth'])}", lid, fc["joists"],
                          fc["joist_m"], 0.0, 0.0)
                    s.add("Floor framing", f"{item} · {tr('Rim joist')}",
                          lid, 0, fc["rim_m"], 0.0, 0.0)
                    if fc["header_m"] > 0:
                        s.add("Floor framing",
                              f"{item} · {tr('Doubled round openings')}",
                              lid, 0, fc["header_m"], 0.0, 0.0)
                    if fc.get("blocking_m", 0.0) > 0:    # (mid-span, 4b)
                        s.add("Floor framing",
                              f"{item} · {tr('Blocking')}", lid, 0,
                              fc["blocking_m"], 0.0, 0.0)
                    if fc.get("fill", 0.0) > 0:
                        s.add("Floor framing",
                              f"{item} · {tr('Insulation')}", lid, 0, 0.0,
                              0.0, fc["fill"])
        elif typ == "column":
            base = float(e.get("base", 0.0))
            h = (li["under"] - li["z0"] - base) \
                if e.get("height", "level") == "level" else float(e["height"])
            if e.get("shape") == "round":
                sec = math.pi * (float(e["w"]) / 2) ** 2
                item = f"{tr('Round column')} Ø{_cm(e['w'])}"
            elif S.is_poly(e):            # its own outline (C1, 12/11)
                sec = S.poly_area(e)       # (exact: its arcs too, 17/11)
                item = (f"{tr('Shaped column')} {_cm(e['w'])} × "
                        f"{_cm(e['d'])} ({len(e['pts'])} {tr('corners')})")
            else:
                sec = float(e["w"]) * float(e["d"])
                item = f"{tr('Column')} {_cm(e['w'])} × {_cm(e['d'])}"
            # the section library, its form (sectionlib.py — phase 4): a
            # table steel by its name; a tube less its inside; narrowing,
            # its true volume (each band a frustum, as built)
            from . import sectionlib as SL
            steel = SL.steel_of(e)
            if steel:
                item = steel
            if SL.hollow(e) > 0:
                sec = SL.section_area(
                    e, sec, S.poly_local(e) if S.is_poly(e) else None)
                item += (f" · {tr('tube')} "
                         f"{round(SL.hollow(e) * 1000, 1):g} mm")
            if SL.taper(e) < 1.0:
                item += f" · {tr('narrows to')} {round(SL.taper(e) * 100)} %"
                if SL.entasis(e):
                    item += f" {tr('(entasis)')}"
            s.add("Columns", item, lid, 1, h, 0.0,
                  sec * h * SL.volume_factor(e))
        elif typ == "beam":
            # (along its curve, along its slope: phase 2, 17/11/2026)
            from . import beamshape as BS
            L = BS.length3d(e)
            item = f"{tr('Beam')} {_cm(e['w'])} × {_cm(e['h'])}"
            if BS.section(e) != "rect":          # (its section: apart)
                from .beamshapetab import SECTIONS
                item += f" {tr(dict(SECTIONS)[BS.section(e)])}"
            s.add("Beams", item, lid, 1, L, 0.0, BS.volume(e))
        elif typ == "footing":
            if e.get("kind") == "strip":
                L = math.dist(e["a"], e["b"])
                s.add("Footings", f"{tr('Strip footing')} {_cm(e['w'])} × "
                      f"{_cm(e['d'])}", lid, 1, L, 0.0,
                      L * float(e["w"]) * float(e["d"]))
            elif S.is_poly(e):            # its own outline (C1, 12/11)
                a = S.poly_area(e)         # (exact: its arcs too, 17/11)
                s.add("Footings", f"{tr('Shaped pad footing')} "
                      f"{_cm(e['w'])} × {_cm(e['d'])} "
                      f"({len(e['pts'])} {tr('corners')})", lid, 1, 0.0,
                      0.0, a * float(e["d"]))
            else:
                s.add("Footings", f"{tr('Pad footing')} {_cm(e['w'])} × "
                      f"{_cm(e['w'])} × {_cm(e['d'])}", lid, 1, 0.0, 0.0,
                      float(e["w"]) ** 2 * float(e["d"]))
        elif typ == "roof" and e.get("kind") == "canopy":
            # a CANOPY / a pergola (R4 lot 3 — canopy.count): its covering
            # and what holds it, as built
            from . import canopy as CN
            cc = CN.count(e, doc, S.roof_base(e, li), li)
            item = type_label("roof", e)
            cl = CN.frame(e)[3]
            s.add("Canopies", item, lid, 1, cl, cc.get("area", 0.0),
                  cc.get("vol", 0.0))
            for key, name, many in (
                    ("glass", "Glass", ""), ("sheets", "Metal sheets", ""),
                    ("frame_m", "Steel frame", ""),
                    ("braces", "Knee braces", "brace_m"),
                    ("rods", "Tie rods", "rod_m"),
                    ("posts", "Posts", "post_m"),
                    ("slats", "Slats", "slat_m"), ("beam_m", "Beams", "")):
                v = cc.get(key, 0)
                if not v:
                    continue
                full = f"{item} · {tr(name)}"
                if many:                 # how many, and their metres
                    s.add("Canopies", full, lid, int(v), cc.get(many, 0.0),
                          0.0, 0.0)
                elif key.endswith("_m"):
                    s.add("Canopies", full, lid, 0, v, 0.0, 0.0)
                else:                    # m²
                    s.add("Canopies", full, lid, 0, 0.0, v, 0.0)
        elif typ == "roof":
            faces = built_roofs.get(e["id"])
            gc = S.roof_glass_count(doc, elevations, e)
            a = gc["area"] if gc else roof_area(faces) if faces else 0.0
            if a <= 0:               # (no tile faces — a flat one: its plan)
                a = _area(e["corners"])
            s.add("Roofs", type_label("roof", e), lid, 1, 0.0, a, 0.0)
            if gc:
                # a GLASS roof (R2, 05/12/2026): its glass, panels, bars
                item = type_label("roof", e)
                if gc["glass"] > 0:
                    s.add("Roof glazing", f"{item} · {tr('Glass')}", lid, 0,
                          0.0, gc["glass"], 0.0)
                if gc["panel"] > 0:
                    s.add("Roof glazing", f"{item} · {tr('Opaque panels')}",
                          lid, 0, 0.0, gc["panel"], 0.0)
                if gc["bars_m"] > 0:
                    s.add("Roof glazing", f"{item} · {tr('Glazing bars')}",
                          lid, 0, gc["bars_m"], 0.0, 0.0)
            # its OPENINGS and ROOF WINDOWS (R1, 05/12/2026)
            if e.get("holes") or e.get("rwin"):
                from . import roofcut as RC
                cc = RC.count(e)
                item = type_label("roof", e)
                if cc["holes"]:
                    s.add("Roof openings", f"{item} · {tr('Openings')}", lid,
                          cc["holes"], 0.0, cc["hole_m2"], 0.0)
                for size, n in sorted(cc["windows"].items()):
                    s.add("Roof openings",
                          f"{item} · {tr('Roof window')} {size} cm", lid, n,
                          0.0, 0.0, 0.0)
            # its CHIMNEYS (R5 lot 2, 07/12/2026 — roofchim.py): each
            # one's height as built; masonry's volume (its flue apart)
            if e.get("chim"):
                from . import roofchim as CH
                for c, hh in CH.heights(doc, e, li):
                    if c.get("k") == "metal":
                        s.add("Chimneys", f"{tr('Metal flue')} "
                              f"{CH.label(c)} cm", lid, 1, hh, 0.0, 0.0)
                    else:
                        sec = CH.outline(c).area - CH._flue(c).area
                        s.add("Chimneys", f"{tr('Masonry chimney')} "
                              f"{CH.label(c)} cm", lid, 1, hh, 0.0,
                              sec * hh)
            # its DORMERS (R5 lot 3, 07/12/2026 — roofdormer.py): each one
            # by its kind and width, its walls' m²; its window
            if e.get("dorm"):
                from . import roofdormer as DM
                names = {"gable": tr("Gable dormer"),
                         "shed": tr("Shed dormer"),
                         "flat": tr("Flat dormer")}
                for d, area, win in DM.counted(doc, e, li):
                    s.add("Dormers", f"{names.get(d['k'], d['k'])} "
                          f"{DM.label(d)} cm", lid, 1, 0.0, area, 0.0)
                    if win is not None:
                        s.add("Dormers", f"{tr('Dormer window')} "
                              f"{round(win[0] * 100)} × "
                              f"{round(win[1] * 100)} cm", lid, 1, 0.0,
                              0.0, 0.0)
            # its SOLAR PANELS (R7 lot 1, 08/12/2026 — roofsolar.py): by
            # their size and watts — how many, their m²; their kWp on the
            # row's name (below, once the levels are summed)
            if e.get("sol"):
                from . import roofsolar as SO
                for it, n, area in SO.counted(doc, e, li):
                    item = (f"{tr('Solar panel')} {SO.label(it)} cm, "
                            f"{it['W']} W")
                    s.watts[item] = it["W"]
                    s.add("Solar panels", item, lid, n, 0.0, area, 0.0)
            # its GUTTERS and DOWNPIPES (R6, 05/12/2026)
            if e.get("gtr") or e.get("dpa"):
                from . import roofdrain as RD
                dc = RD.count_in(doc, elevations, e)
                item = type_label("roof", e)
                if dc["gutter_m"] > 0:
                    g = tr("Half-round") if RD.gutter_of(e) == "half"                         else tr("Box")
                    w = f"{round(RD.width(e) * 100, 1):g}"
                    s.add("Roof drainage",
                          f"{item} · {tr('Gutter')} {g} {w} cm", lid, 0,
                          dc["gutter_m"], 0.0, 0.0)
                if dc["pipes"]:
                    d = f"{round(RD.diameter(e) * 100, 1):g}"
                    s.add("Roof drainage",
                          f"{item} · {tr('Downpipes')} ⌀{d} cm", lid,
                          dc["pipes"], dc["pipe_m"], 0.0, 0.0)
            # in layers: each one's area; its rafters (step 2b)
            rc = S.roof_count(doc, elevations, e)
            item = type_label("roof", e)
            fr = rc.get("rafters") is not None or \
                rc.get("trusses") is not None
            for la, la_a in rc.get("layers") or ():
                if len(rc["layers"]) < 2 or (fr and la["role"] == "core"):
                    continue
                name = tr(la.get("name") or la.get("role", ""))
                s.add("Roof layers", f"{item} · {name} {_cm(la['t'])}",
                      lid, 0, 0.0, la_a, la_a * float(la["t"]))
            # its eaves' boards (fascia, soffit — 2026-11-02)
            if rc.get("fascia_m"):
                s.add("Roof framing", f"{item} · {tr('Fascia')}", lid, 0,
                      rc["fascia_m"], 0.0, 0.0)
            if rc.get("soffit_m2"):
                s.add("Roof framing", f"{item} · {tr('Soffit')}", lid, 0,
                      0.0, rc["soffit_m2"], 0.0)
            if rc.get("trusses") is not None:
                # its trusses (PLANO_TELHADO_ASNAS D10): how many, of what
                # shape over what span; their timber, apart
                from .framing import TRUSS_NAMES
                n = rc["trusses"]
                s.add("Roof framing", f"{item} · {tr('Trusses')} "
                      f"{tr(TRUSS_NAMES[rc['pattern']])} "
                      f"{_m(rc['span'])} m", lid, n, 0.0, 0.0, 0.0)
                for key, name in (("top_m", "Top chords"),
                                  ("bottom_m", "Bottom chords"),
                                  ("web_m", "Webs")):
                    if rc[key] > 0:
                        s.add("Roof framing", f"{item} · {tr(name)} "
                              f"{_cm(rc['depth'])}", lid, 0, rc[key],
                              0.0, 0.0)
                if rc["barge"]:
                    s.add("Roof framing", f"{item} · {tr('Barge rafters')}",
                          lid, rc["barge"], rc["barge_m"], 0.0, 0.0)
                if rc.get("fill", 0.0) > 0:
                    s.add("Roof framing", f"{item} · {tr('Insulation')}",
                          lid, 0, 0.0, 0.0, rc["fill"])
            elif fr:
                s.add("Roof framing", f"{item} · {tr('Rafters')} "
                      f"{_cm(rc['depth'])}", lid, rc["rafters"],
                      rc["rafter_m"], 0.0, 0.0)
                if rc["ridge_m"] > 0:
                    s.add("Roof framing", f"{item} · {tr('Ridge board')}",
                          lid, 1, rc["ridge_m"], 0.0, 0.0)
                if rc.get("hip_m", 0) > 0:          # (a hip roof — 4d)
                    s.add("Roof framing", f"{item} · {tr('Hip rafters')}",
                          lid, 4, rc["hip_m"], 0.0, 0.0)
                if rc.get("fill", 0.0) > 0:
                    s.add("Roof framing", f"{item} · {tr('Insulation')}",
                          lid, 0, 0.0, 0.0, rc["fill"])
        elif typ == "guard":
            pts = e.get("pts") or []
            L = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            if e.get("closed") and len(pts) > 2:
                L += math.dist(pts[-1], pts[0])
            s.add("Low walls", type_label("guard", e), lid,
                  1, L, L * float(e.get("h", 0.0)), 0.0)
        elif typ == "glazing":
            if e.get("a") and e.get("b"):          # free: its two points
                L, h = math.dist(e["a"], e["b"]), float(e.get("h", 0.0))
            else:                                  # in an Opening: its size
                o = next((x for x in ops if x["id"] == e.get("op")), None)
                L, h = ((float(o["w"]), float(o["h"])) if o is not None
                        else (0.0, 0.0))
            s.add("Grids", type_label("glazing", e), lid, 1, L, L * h, 0.0)
        elif typ == "street":
            a, w, c = streets.get(e["id"], (0.0, 0.0, 0.0))
            s.add("Streets", tr("Asphalt"), lid, 1, 0.0, a, 0.0)
            if w > 0:
                s.add("Streets", tr("Sidewalk"), lid, 0, 0.0, w, 0.0)
                s.add("Streets", tr("Curb"), lid, 0, c, 0.0, 0.0)
        elif typ == "shaped":
            # a piece adopted as it is: by its category — a solid's volume,
            # its faces' area (an open one: its area only)
            from . import shaped as SP
            vol = SP.volume(e)
            item = tr(SP.CAT_LABEL.get(e.get("cat"), "Other"))
            s.add("Adopted pieces", item, lid, 1, 0.0,
                  0.0 if vol > 0 else SP.area(e), vol)
        elif typ == "panel":
            # a «Pattern panel» (patternface.py — P3 D6): its outline's
            # area, by its pattern (a linked one: its element's top)
            from . import patternface as PF
            a = PF.area(e) if not e.get("on") else _panel_on_area(doc, e)
            pid = (e.get("pattern") or {}).get("id")
            name = tr("Plain")
            if pid:
                try:
                    from . import patterns as _PT
                    name = tr((_PT.get(pid) or {}).get("name") or pid)
                except ImportError:         # (the Lite: no patterns)
                    name = pid
            s.add("Pattern panels", name, lid, 1, 0.0, a, 0.0)
        elif typ == "drapery":
            from . import interior as IN
            label = type_label("drapery", e)
            for q in IN.measures(e, doc, info):
                cat = "Blinds" if q["blind"] else "Curtains"
                s.add(cat, f"{label} {_m(q['w'])} × {_m(q['h'])}", lid,
                      q["n"], q["track"], q["n"] * q["w"] * q["h"], 0.0)
                if q["cloth"] > 0:
                    s.add(cat, f"{label} · {tr('Fabric')}", lid, 0, 0.0,
                          q["cloth"], 0.0)
        elif typ == "fceiling":
            _ceiling_rows(s, e, doc, info, lid)
        elif typ in ("stair", "ramp"):
            cat = "Stairs" if typ == "stair" else "Ramps"
            s.add(cat, f"{type_label(typ, e)} {_m(e['w'])}", lid, 1)

    # ---- pavings (on the plot; the ground level's) -----------------------------------
    if doc.get("plot") and doc.get("pavings"):
        try:
            from . import paving as PV
            seen = PV.seen_areas(doc)
            lid = PV.ground_level(doc) or ""
            for rec in doc["pavings"]:
                a = seen.get(rec["id"], 0.0)
                if a > 1e-6:
                    s.add("Paving", tr(PV.card(rec.get("card"))["label"]),
                          lid, 1, 0.0, a, 0.0)
        except Exception:  # noqa: BLE001 — none listed, the rest stays
            pass

    # ---- rooms ------------------------------------------------------------------------
    try:
        from . import spaces
        for lid in order:
            for room in spaces.of_level(doc, lid):
                s.add("Rooms", room["name"], lid, 1, 0.0, room["area"], 0.0)
    except Exception:  # noqa: BLE001 — no rooms found: none listed
        pass

    # ---- excavations --------------------------------------------------------------------
    if doc.get("plot"):
        from . import terrain
        for g in doc.get("digs") or []:
            try:
                v = (volumes or {}).get(g["id"])
                if v is None:
                    v = terrain.volume(g, doc)
            except Exception:  # noqa: BLE001
                continue
            name = g.get("name") or ""
            if terrain.is_fill(g):
                name = f"{tr('Fill')} — {name}"
            s.add("Excavations", name, "", 1, 0.0, 0.0, abs(float(v)))

    # ---- the rows: per level, then «All levels» ---------------------------------------
    rank = {c: i for i, c in enumerate(CATEGORIES)}
    lrank = {lid: i for i, lid in enumerate(order)}
    groups: dict = {}                   # (cat, item) → its levels' rows
    for (cat, item, lid), (n, L, a, v) in s.rows.items():
        groups.setdefault((cat, item), []).append(
            (lrank.get(lid, -1), {"cat": cat, "item": item,
                                  "level": names.get(lid, ""), "n": n,
                                  "length": L, "area": a, "volume": v}))
    out = []
    # (a build-up reads as it is built: top to bottom, outside to inside —
    # the layers keep the order they were added in, never the alphabet's;
    # sorted() is stable, so each element's stay together in order)
    layered = {"Wall layers", "Slab layers", "Roof layers"}
    for key in sorted(groups, key=lambda k: (
            rank.get(k[0], 99),
            k[1].split(" · ")[0] if k[0] in layered else k[1])):
        rows = [r for _k, r in sorted(groups[key], key=lambda x: x[0])]
        out += rows
        if len(rows) > 1:            # on more than one level: its total
            out.append({"cat": key[0], "item": key[1],
                        "level": tr("All levels"),
                        "n": sum(r["n"] for r in rows),
                        "length": sum(r["length"] for r in rows),
                        "area": sum(r["area"] for r in rows),
                        "volume": sum(r["volume"] for r in rows)})
    for r in out:
        # SOLAR PANELS (R7): each row's peak power, from its own count
        w = s.watts.get(r["item"]) if r["cat"] == "Solar panels" else None
        if w:
            r["item"] = f"{r['item']} — {r['n'] * w / 1000:.2f} kWp"
    return out


def _slab_layers(s: _Sum, doc: dict, e: dict, item: str, a: float,
                 wallfoot) -> None:
    """A slab with LAYERS (slab layers, D7): each layer, area and volume —
    the finishes ON the core laid between the walls (``wallfoot`` out), the
    core and what is under it the whole slab; and each room's FLOOR on it,
    by room and by the material of its top (the floor finish)."""
    from shapely.geometry import Polygon
    lid = e["level"]
    ls = S.slab_layers(e)
    k = float(e["t"]) / (sum(float(L["t"]) for L in ls) or float(e["t"]))
    core = next(i for i, L in enumerate(ls) if L["role"] == "core")
    try:
        poly = Polygon(e["corners"], e.get("holes") or []).buffer(0)
        floor = poly.difference(wallfoot) if wallfoot is not None else poly
        a_top = floor.area
    except Exception:  # noqa: BLE001 — the slab's own area
        floor, a_top = None, a
    framed = S.slab_frame(e) is not None
    for i, L in enumerate(ls):
        if framed and i == core:         # (its joists: «Floor framing»)
            continue
        la = a_top if i < core else a
        t = float(L["t"]) * k
        name = L.get("name") or tr("Core" if L["role"] == "core"
                                   else "Finish")
        s.add("Slab layers", f"{item} · {name} {_cm(t)}", lid, 0, 0.0,
              la, la * t)
    if core == 0 or floor is None:
        return
    from . import materials as MT
    for room in S.level_rooms(doc, lid):
        try:
            ra = floor.intersection(room["poly"]).area
        except Exception:  # noqa: BLE001
            continue
        if ra < 1e-4:
            continue
        fid = S.floor_id(e["id"], room)
        ref = MT.resolve(doc, "floor", fid, "top") \
            or MT.DEFAULTS["floor"]["top"]
        mat = MT.ref_label(ref)
        s.add("Floors", f"{room['name']} · {mat}", lid, 1, 0.0, ra, 0.0)
        s.add("Floor finishes", mat, lid, 0, 0.0, ra, 0.0)


def roof_area(faces) -> float:
    """A roof's covered area: its faces turned UP (the top of its slopes,
    as built: overhangs, hips, valleys) — not its underside nor its
    edges."""
    def newell(loop):
        nx = ny = nz = 0.0
        n = len(loop)
        for i in range(n):
            p, q = loop[i], loop[(i + 1) % n]
            nx += (p[1] - q[1]) * (p[2] + q[2])
            ny += (p[2] - q[2]) * (p[0] + q[0])
            nz += (p[0] - q[0]) * (p[1] + q[1])
        return nx / 2, ny / 2, nz / 2

    total = 0.0
    for f in faces or []:
        loop = f["loop"] if isinstance(f, dict) else f
        holes = (f.get("holes") or []) if isinstance(f, dict) else []
        if isinstance(f, dict) and f.get("color") not in (
                None, S.ROOF_COLOR, S.METAL_COLOR):   # (sheets: R3 lot 4)
            continue
        nx, ny, nz = newell(loop)
        a = math.sqrt(nx * nx + ny * ny + nz * nz)
        if a > 1e-9 and nz / a > 0.05:                  # faces turned up
            total += a - sum(math.hypot(*newell(h)) for h in holes)
    return total


def delimiter() -> tuple[str, str]:
    """(field separator, decimal mark) a spreadsheet in the language reads:
    «;» and «,» for Portuguese / German (Excel there), else «,» and «.»."""
    from . import i18n
    return (";", ",") if i18n.current() in ("pt-BR", "de") else (",", ".")


def write(path: str, rows: list, imperial: bool = False) -> int:
    """The rows to ``path`` (UTF-8 with a BOM: Excel reads the accents).
    Returns the rows written."""
    sep, dec = delimiter()
    k = 1 / FT if imperial else 1.0
    u = ("ft", "ft²", "ft³") if imperial else ("m", "m²", "m³")

    def num(v, p):
        if not v:
            return ""
        return f"{v:.{p}f}".replace(".", dec)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        wr = csv.writer(fh, delimiter=sep)
        wr.writerow([tr("Category"), tr("Item"), tr("Level"), tr("Count"),
                     f"{tr('Length')} ({u[0]})", f"{tr('Area')} ({u[1]})",
                     f"{tr('Volume')} ({u[2]})"])
        for r in rows:
            wr.writerow([tr(r["cat"]), r["item"], r["level"],
                         r["n"] or "", num(r["length"] * k, 2),
                         num(r["area"] * k * k, 2),
                         num(r["volume"] * k ** 3, 3)])
    return len(rows)
