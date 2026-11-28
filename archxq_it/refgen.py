# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The REFERENCE GENERATOR's drawing (PLANO_PLANTA_LIMPA.md — his idea,
26/11/2026): a level's plan as CLEAN as he wants it, to keep or to trace
over — from the walls alone up to the normal plan, in the colour he picks.

``drawing(doc, level_id, opts)`` gives the level in MODEL metres, as plain
pieces: wall outlines, the openings' two jambs (their LIMITS only — the
wall runs on over them, his call 26/11) or their whole symbols, columns,
beams, stairs, rooms' names and the dimension chains. ``page(drawings,
opts)`` lays them on paper at the scale, every level in ONE frame (the
pages lie on each other). The window (``refgenui``) paints them.

Not the sheets (his rule, 26/11: «if it feels like the documentation, the
idea fails»): nothing here reads or writes a sheet; the dimensions are
worked out by the sheets' own pure rules (``plansheet``), the drawing is
ours.
"""
from __future__ import annotations

import math

#: what comes in, simplest first
WHAT = ("walls", "limits", "symbols")
#: the walls drawn as
WALL_STYLES = ("outline", "solid", "hatch")
#: the dimensions
DIMS = ("none", "total", "outside", "inside")
SCALES = (50, 75, 100, 125, 200)
PAPERS_MM = {"A4": (297.0, 210.0), "A3": (420.0, 297.0),
             "A2": (594.0, 420.0), "A1": (841.0, 594.0),
             "A0": (1189.0, 841.0)}
#: the inks offered (his list, 26/11: black, white, pink, green…)
INKS = (("black", "#111111"), ("white", "#ffffff"), ("pink", "#e0559a"),
        ("green", "#1f9d55"), ("blue", "#2f7df6"), ("red", "#d33a2c"))
BACKS = ("white", "clear", "black")
#: the pens, mm on paper: (walls, the rest, dimensions)
LINES = {"fine": (0.18, 0.13, 0.10), "normal": (0.35, 0.25, 0.13),
         "heavy": (0.50, 0.35, 0.18)}
#: the outside rows' offsets from the walls, mm on paper (as the sheets')
DIM_ROWS_MM = (9.0, 16.0, 23.0)
TEXT_MM = 2.5                   # NBR 8402: no text under 2.5 mm on paper
MARGIN_MM = 10.0                # round the drawing (a page fitted to it)
DIM_ROOM_MM = 30.0              # …and room for the outside dimensions
LEGEND_MM = 8.0                 # the legend's strip, under the drawing
HATCH_MM = 1.5                  # the hatch's spacing on paper
PT_MM = 25.4 / 72.0             # a PDF point, in mm
#: the outside dimensions' side → away from the walls, on the page (y down)
OUT_DIRS = {"S": (0.0, 1.0), "N": (0.0, -1.0), "W": (-1.0, 0.0),
            "E": (1.0, 0.0)}
LABEL_GAP_MM = 0.8              # the room between two numbers on one line
#: a number's baseline over its line, mm on paper, per tier: 0 in its
#: piece, 1 a row up, -1 under the line (a piece too short for its number)
TIER_LIFT = {0: 0.9, 1: 0.9 + TEXT_MM + 0.6, -1: -(0.9 + TEXT_MM)}

#: the window's first choice (D4): the cleanest reference to draw over
DEFAULTS = {"levels": "this", "what": "limits", "columns": False,
            "stairs": False, "rooms": False, "walls": "outline",
            "dims": "none", "ink": "black", "custom": "#111111",
            "back": "white", "line": "normal", "format": "pdf", "dpi": 300,
            "scale": 100, "paper": "fit", "legend": True}


def options(saved: dict | None) -> dict:
    """The choices: the saved ones over the defaults, the unknown left out."""
    out = dict(DEFAULTS)
    for k, v in (saved or {}).items():
        if k in out and type(v) is type(out[k]):
            out[k] = v
    if out["what"] not in WHAT:
        out["what"] = DEFAULTS["what"]
    if out["walls"] not in WALL_STYLES:
        out["walls"] = DEFAULTS["walls"]
    if out["dims"] not in DIMS:
        out["dims"] = DEFAULTS["dims"]
    if out["scale"] not in SCALES:
        out["scale"] = DEFAULTS["scale"]
    if out["paper"] != "fit" and out["paper"] not in PAPERS_MM:
        out["paper"] = "fit"
    if out["line"] not in LINES:
        out["line"] = "normal"
    if out["back"] not in BACKS:
        out["back"] = "white"
    if out["format"] not in ("pdf", "png"):
        out["format"] = "pdf"
    if out["dpi"] not in (150, 300):
        out["dpi"] = 300
    return out


def ink(opts: dict) -> str:
    if opts.get("ink") == "custom":
        return opts.get("custom") or "#111111"
    return dict(INKS).get(opts.get("ink"), "#111111")


def unseen(opts: dict) -> bool:
    """A light ink on a light page: the lines vanish — and a «Clear» page
    comes back into References on WHITE (the PDF's picture), so it counts
    as light too. Only a black background shows a white ink."""
    if opts.get("back") == "black":
        return False
    h = ink(opts).lstrip("#")
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except (ValueError, IndexError):
        return False
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.85


# ---- one level, in model metres -----------------------------------------------------
def _seg_point(seg, s: float, c: float):
    """The point ``s`` along a straight centre, ``c`` to its left."""
    p0, u = seg.p0, seg.u
    return (p0[0] + u[0] * s - u[1] * c, p0[1] + u[1] * s + u[0] * c)


def jambs(o: dict, wall: dict, walls) -> list:
    """An opening's LIMITS: its two jambs across the wall — a corner
    window's two outer ones (at the corner the walls meet: nothing)."""
    from . import walls as W
    try:
        from . import openingtools as OT
        parts = OT.plan_parts(o, wall, walls)
    except Exception:  # noqa: BLE001 — as a plain opening
        parts = [(wall, W.centre(wall), o, None)]
    out = []
    for w, seg, rec, end in parts:
        if getattr(seg, "kind", "line") != "line":
            continue                      # (openings stand in straight walls)
        t = float(w["t"]) / 2.0
        s0 = float(rec["pos"]) - float(rec["w"]) / 2.0
        s1 = float(rec["pos"]) + float(rec["w"]) / 2.0
        for s, tag in ((s0, "lo"), (s1, "hi")):
            if tag != end:
                out.append((_seg_point(seg, s, -t), _seg_point(seg, s, t)))
    return out


def hatch(polys, spacing: float, angle: float = math.pi / 4) -> list:
    """45° lines ``spacing`` apart (model metres) inside the polygons, cut
    exactly at their outlines — real segments (a PDF read back takes them
    as they are, nothing clipped by the painter)."""
    from shapely.geometry import LineString, MultiLineString
    from shapely.ops import unary_union
    if not polys or spacing <= 0:
        return []
    U = unary_union(polys)
    if U.is_empty:
        return []
    x0, y0, x1, y1 = U.bounds
    ca, sa = math.cos(angle), math.sin(angle)
    # lines along (ca, sa), stepped along their normal (−sa, ca)
    corners = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    ds = [-x * sa + y * ca for x, y in corners]
    ts = [x * ca + y * sa for x, y in corners]
    t0, t1 = min(ts) - 1.0, max(ts) + 1.0
    lines = []
    k = math.floor(min(ds) / spacing)
    while k * spacing <= max(ds):
        d = k * spacing
        a = (-sa * d + ca * t0, ca * d + sa * t0)
        b = (-sa * d + ca * t1, ca * d + sa * t1)
        lines.append(LineString([a, b]))
        k += 1
    cut = U.intersection(MultiLineString(lines))
    out = []
    for g in getattr(cut, "geoms", [cut]):
        if g.geom_type == "LineString" and g.length > 1e-6:
            cs = list(g.coords)
            out.append((cs[0], cs[-1]))
        elif hasattr(g, "geoms"):
            for h in g.geoms:
                if h.geom_type == "LineString" and h.length > 1e-6:
                    cs = list(h.coords)
                    out.append((cs[0], cs[-1]))
    return out


def _style(doc: dict) -> dict:
    """The sheets' language and units for the numbers (a decimal comma in
    Portuguese and German) — only that: nothing of a sheet's look."""
    from . import docstyle as DS
    try:
        from .studio import style_of
        return style_of(doc)
    except Exception:  # noqa: BLE001 — no host: the built-in
        return DS.resolve()


def drawing(doc: dict, lid: str, opts: dict, elevations=None) -> dict:
    """Level ``lid`` as plain pieces, model metres: {"walls" [(outer,
    holes)], "jambs" [(a, b)], "symbols" [(a, b)], "columns" [(outer,
    holes)],
    "beams" [loop], "stairs" [loop], "stair_marks" [(a, b)], "rooms" [(x,
    y, name)], "dims" [{"a", "b", "side", "off", "label"}], "box" (x0, y0,
    x1, y1) or None, "name"}."""
    from . import docstyle as DS
    from . import structure as S
    from . import walls as W
    if elevations is None:
        from . import model
        elevations = model.elevations
    lv = next((r for r in doc.get("levels") or [] if r["id"] == lid), None)
    out = {"walls": [], "jambs": [], "symbols": [], "columns": [],
           "beams": [], "stairs": [], "stair_marks": [], "rooms": [],
           "dims": [], "box": None, "name": lv["name"] if lv else lid,
           "id": lid}
    if lv is None:
        return out
    walls = [w for w in doc.get("walls") or [] if w.get("level") == lid
             and W.why_not(w) is None]
    byid = {w["id"]: w for w in walls}
    openings = [o for o in doc.get("openings") or [] if o.get("wall") in byid]
    for pcs in W.plan(walls).values():
        for pc in pcs:
            out["walls"].append(([tuple(p) for p in pc["outer"]],
                                 [[tuple(p) for p in h]
                                  for h in pc.get("holes") or []]))
    what = opts.get("what", "limits")
    if what in ("limits", "symbols"):
        for o in openings:
            w = byid[o["wall"]]
            if w.get("kind", "line") != "line":
                continue
            if what == "limits":
                out["jambs"] += jambs(o, w, byid)
                continue
            try:
                from . import openingtools as OT
                out["symbols"] += OT.plan_lines(o, w, byid)
            except Exception:  # noqa: BLE001 — its limits, never nothing
                out["jambs"] += jambs(o, w, byid)
    els = [e for e in doc.get("structure") or [] if e.get("level") == lid
           and S.why_not(e) is None]
    if opts.get("columns"):
        for c in (e for e in els if e["type"] == "column"):
            out["columns"].append(([tuple(p) for p in
                                    S.column_outline(c, 0.0)],
                                   [[tuple(p) for p in h]
                                    for h in S.column_holes(c)]))
        beams = [e for e in els if e["type"] == "beam"]
        if beams:
            for pcs in W.plan([S.as_wall(e, shrink=0.0)
                               for e in beams]).values():
                out["beams"] += [pc["outer"] for pc in pcs]
    if opts.get("stairs"):
        for r in (e for e in els if e["type"] in ("stair", "ramp")):
            try:
                if r["type"] == "ramp":
                    from . import ramps as R
                    zs, ze = R.heights(r, doc, elevations)
                    polys = R.footprints(r, zs, ze, R.length_of(r, zs, ze))
                    marks = R.plan_marks(r, doc, elevations)
                else:
                    from . import stairs as ST
                    polys = ST.footprints(r, doc, elevations)
                    marks = ST.plan_marks(r, doc, elevations)
            except Exception:  # noqa: BLE001 — one not drawable: the rest
                continue
            out["stairs"] += [[tuple(p[:2]) for p in poly] for poly in polys]
            out["stair_marks"] += [((float(a[0]), float(a[1])),
                                    (float(b[0]), float(b[1])))
                                   for a, b in marks]
    rooms = []
    if opts.get("rooms") or opts.get("dims") == "inside":
        try:
            from . import spaces
            rooms = spaces.of_level(doc, lid)
        except Exception:  # noqa: BLE001 — no rooms then
            rooms = []
    if opts.get("rooms"):
        out["rooms"] = [(float(r["at"][0]), float(r["at"][1]), r["name"])
                        for r in rooms]
    pts = [p for outer, _h in out["walls"] + out["columns"] for p in outer]
    pts += [p for loop in out["stairs"] + out["beams"] for p in loop]
    if pts:
        out["box"] = (min(p[0] for p in pts), min(p[1] for p in pts),
                      max(p[0] for p in pts), max(p[1] for p in pts))
    out["dims"] = dims(doc, walls, openings if what != "walls" else [],
                       rooms, opts.get("dims", "none"), _style(doc), DS)
    return out


def dims(doc, walls, openings, rooms, mode: str, style: dict, DS) -> list:
    """The dimension chains by the sheets' own rules (``plansheet``):
    «total» the overall size each side, «outside» + the chain through the
    corners and openings, «inside» + one chain across the rooms each way.
    The openings measured only when they are drawn."""
    if mode == "none" or not walls:
        return []
    from . import plansheet as PS
    try:
        U = PS._union(walls)
    except Exception:  # noqa: BLE001 — no dimensions, never no drawing
        return []
    if U.is_empty:
        return []
    try:
        from . import cornerwin as CW
        parts = CW.split(walls, openings, outside=True)
    except Exception:  # noqa: BLE001
        parts = list(openings)
    rows = 1 if mode == "total" else 2
    out = []
    for d in PS.outside_dims(walls, parts, U, rows):
        out.append({"a": tuple(d["a"]), "b": tuple(d["b"]), "side": d["side"],
                    "off": DIM_ROWS_MM[0 if d["row"] == 1 or rows == 1
                                       else 1],
                    "label": DS.length(math.dist(d["a"], d["b"]), style)})
    if mode == "inside":
        try:
            for d in PS.inside_dims(U, rooms, walls):
                out.append({"a": tuple(d["a"]), "b": tuple(d["b"]),
                            "side": "h" if d["axis"] == "h" else "v",
                            "off": 0.0,
                            "label": DS.length(math.dist(d["a"], d["b"]),
                                               style)})
        except Exception:  # noqa: BLE001 — the outside ones still come
            pass
    return out


def label_mm(s: str) -> float:
    """A number's width on paper, mm (Arial's widths at the text's size —
    the painter's font: ``TEXT_MM / 0.72`` the em)."""
    em = TEXT_MM / 0.72
    return sum(0.556 if c.isdigit() else 0.278 if c in ".,'" else 0.6
               for c in s) * em


def tiers(items: list) -> list:
    """Where each dimension's number goes (``TIER_LIFT``'s keys), the
    dimensions ON THE PAGE ({"a", "b" mm, "side", "off", "label"}): in its
    piece when it fits there; else a row up, else under the line — never on
    a neighbour's number of the same line (a short piece by a long one: the
    «0.20» over «2.68»). Past three rows (never seen): a row up anyway."""
    groups: dict = {}
    for i, d in enumerate(items):
        a, b = d["a"], d["b"]
        o = OUT_DIRS.get(d.get("side"), (0.0, 0.0))
        off = d.get("off", 0.0) if d.get("side") in OUT_DIRS else 0.0
        la = (a[0] + o[0] * off, a[1] + o[1] * off)
        lb = (b[0] + o[0] * off, b[1] + o[1] * off)
        k = 0 if abs(lb[0] - la[0]) >= abs(lb[1] - la[1]) else 1
        lo, hi = sorted((la[k], lb[k]))
        # the outer row's number faces AWAY from the drawing, so the room
        # between the two rows stays for the chain's lifted ones (on S and
        # E a number's own «up» faces the drawing: it goes under its line)
        up = (0.0, -1.0) if k == 0 else (-1.0, 0.0)
        own = -1 if (off > DIM_ROWS_MM[0]
                     and up[0] * o[0] + up[1] * o[1] < 0) else 0
        groups.setdefault((k, round(la[1 - k], 1)), []).append(
            (lo, hi, i, own))
    out = [0] * len(items)
    for g in groups.values():
        used: dict = {0: [], 1: [], -1: []}
        for lo, hi, i, own in sorted(g):
            w = label_mm(items[i]["label"])
            c = (lo + hi) / 2
            span = (c - w / 2 - LABEL_GAP_MM / 2, c + w / 2 + LABEL_GAP_MM / 2)

            def free(t, span=span):
                return all(span[1] <= u0 or span[0] >= u1 for u0, u1 in used[t])
            pick = own if w + LABEL_GAP_MM <= hi - lo and free(own) else next(
                (t for t in (1, -1) if t != own and free(t)), 1)
            used[pick].append(span)
            out[i] = pick
    return out


# ---- on paper ---------------------------------------------------------------------------
def page(drawings: list, opts: dict) -> dict:
    """The page every level is laid on — the SAME frame for all (their
    pages lie on each other): {"w", "h" (mm), "k" (mm per metre), "cx",
    "cy" (the model point at the page's middle), "fits", "paper"}."""
    boxes = [d["box"] for d in drawings if d.get("box")]
    n = int(opts.get("scale", 100))
    k = 1000.0 / n
    if not boxes:
        return {"w": 297.0, "h": 210.0, "k": k, "cx": 0.0, "cy": 0.0,
                "fits": True, "paper": "A4", "scale": n}
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[2] for b in boxes)
    y1 = max(b[3] for b in boxes)
    room = MARGIN_MM + (DIM_ROOM_MM if opts.get("dims", "none") != "none"
                        else 0.0)
    legend = LEGEND_MM if opts.get("legend", True) else 0.0
    need_w = (x1 - x0) * k + 2 * room
    need_h = (y1 - y0) * k + 2 * room + legend
    paper = opts.get("paper", "fit")
    if paper == "fit":
        # in WHOLE points (a PDF's page is kept in points: a page in mm
        # came out up to 0.35 mm bigger than the one the drawing was laid
        # on — the drawing still exact, its page not)
        w = math.ceil(need_w / PT_MM) * PT_MM
        h = math.ceil(need_h / PT_MM) * PT_MM
        fits = True
    else:
        pw, ph = PAPERS_MM[paper]
        # the paper turned the way the drawing is
        w, h = (pw, ph) if need_w >= need_h else (ph, pw)
        fits = need_w <= w + 1e-6 and need_h <= h + 1e-6
    return {"w": float(w), "h": float(h), "k": k, "cx": (x0 + x1) / 2,
            "cy": (y0 + y1) / 2, "fits": fits, "paper": paper, "scale": n,
            "legend_y": float(h) - MARGIN_MM / 2 if legend else None,
            "need": (need_w, need_h)}


def to_page(pg: dict, p) -> tuple:
    """A model point on the page, mm, y down (the drawing's middle at the
    page's, the legend's strip kept under it)."""
    lift = (LEGEND_MM / 2) if pg.get("legend_y") is not None else 0.0
    return (pg["w"] / 2 + (p[0] - pg["cx"]) * pg["k"],
            pg["h"] / 2 - lift - (p[1] - pg["cy"]) * pg["k"])


def legend(drawing_: dict, pg: dict, project: str = "") -> str:
    """«House — Level 1 — 1:100»: the scale written ON the page too (the
    References read it back: ``refimage.scale_from_text``)."""
    parts = [s for s in (project, drawing_.get("name")) if s]
    return " — ".join(parts + [f"1:{pg['scale']}"])


def title(drawing_: dict, pg: dict, project: str = "") -> str:
    """The PDF's own title (D5): read first when it comes back as a
    reference — the scale holds with the legend off."""
    return f"{legend(drawing_, pg, project)} — Scale 1:{pg['scale']}" \
        " — ArchXQ IT Reference Generator"


def file_stem(project: str, level_name: str) -> str:
    raw = " — ".join(s for s in (project, level_name) if s) or "Reference"
    return "".join(ch for ch in raw if ch not in '\\/:*?"<>|').strip()
