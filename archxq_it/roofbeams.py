"""A ROOF ON BEAMS — a porch, a veranda, a carport: no wall under its eaves
(PLANO_TELHADO_TORRE_VIGAS, lot V — his ask 09/12/2026: «telhado de 2
águas sobre vigas e colunas, sem paredes … alpendres, varandas»).

Its keys on a roof record:

    zmode   "beams": its underside rests on the TOP of the beams under its
            eaves (``zb``, kept by ``settle`` as the beams change), passing
            through their outer top edge, as a roof on walls does on theirs
    zb      the beams' top over the level's floor, m (``settle``)
    bw      their width, m: the eave wedge over them is as wide
    gend    its gable ends where no wall stands: "open" (the default),
            "boarded" (timber boards on the end beam) or "glass"
    ow      the sides of its outline that stand against a WALL (the house
            it leans on) — [[x0, y0], [x1, y1]] each: no eave nor gable
            end there, it stops at the wall's face

The one click «Over the walls» makes them too (``loops``): every space
closed by beams — or by beams and the house's walls — gets its roof to the
beams' outer faces. A level with walls only gives what it always gave.
"""
from __future__ import annotations

import math

MODE = "beams"
GENDS = ("open", "boarded", "glass")
#: a beam this near a roof's side (its outer face to the side) holds it
NEAR = 0.05
#: an edge of a closed space shorter than this says nothing of what holds it
MIN_EDGE = 0.20
#: the gable end's boards: thickness (a «Boarded» end)
BOARD_T = 0.025
BOARD_COLOR = (0.78, 0.68, 0.451, 1.0)      # (BLOCK_COLOR's timber, a hair off)


def on_beams(r: dict) -> bool:
    return (r or {}).get("zmode") == MODE


def gend(r: dict) -> str:
    g = (r or {}).get("gend")
    return g if g in GENDS else "open"


def _line(e):
    """A beam's centre line (a curved one along its arc)."""
    if not e.get("m"):
        return [tuple(e["a"]), tuple(e["b"])]
    from . import beamshape as BS
    s = BS.centre(e)
    return [s.at(i / 32) for i in range(33)]


def beam_poly(e):
    """A beam's plan: its centre line ± half its width (as the slab under a
    frame reads it — structure.inside_frame_all)."""
    from shapely.geometry import LineString
    if math.dist(e["a"], e["b"]) < 1e-3:
        return None
    return LineString(_line(e)).buffer(float(e["w"]) / 2, cap_style=3,
                                       join_style=2)


def beam_top(e: dict, height: float) -> float:
    """A beam's BUILT top over its level's floor (structure's beam build:
    1 cm under the floor above, or its own height)."""
    from . import structure as S
    if S.beam_own(e):
        return float(e.get("zt", 2.5)) - S.SHRINK
    return float(height) - S.TOP_GAP


def _ccw(pts):
    a = 0.5 * sum(p[0] * q[1] - q[0] * p[1]
                  for p, q in zip(pts, pts[1:] + pts[:1]))
    return list(pts) if a >= 0 else list(reversed(pts))


def _out(a, b):
    """The outward normal of a counter-clockwise side a→b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy) or 1.0
    return dy / ln, -dx / ln


def _what(a, b, wall_u, beams):
    """What holds the side a→b of a closed space (counter-clockwise): a
    WALL behind it ("wall"), a BEAM ("beam", its record), or nothing —
    read 3 cm outside it, at a quarter, the middle and three quarters,
    the most of them."""
    from shapely.geometry import Point
    nx, ny = _out(a, b)
    votes = {}
    for k in (0.25, 0.5, 0.75):
        p = Point(a[0] + (b[0] - a[0]) * k + nx * 0.03,
                  a[1] + (b[1] - a[1]) * k + ny * 0.03)
        if wall_u is not None and wall_u.contains(p):
            got = ("wall", None)
        else:
            got = next((("beam", e) for e, poly in beams if poly.contains(p)),
                       (None, None))
        votes.setdefault(got[0], []).append(got)
    best = max(votes, key=lambda k: (len(votes[k]), k is not None))
    return votes[best][0]


def loops(walls: list[dict], beams: list[dict], height: float) -> list:
    """The level's spaces closed by BEAMS — or by beams and walls: a roof
    record's part each, {"corners" (to the beams' outer faces, counter-
    clockwise), "ow" (the sides against a wall), "bw", "zb"}. A space
    closed by walls only is not one (``inside_walls_all`` has it)."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
    except ImportError:
        return []
    from . import roof_any
    from . import structure as S
    from . import walls as W
    held = [(e, beam_poly(e)) for e in beams if S.why_not(e) is None]
    held = [(e, p) for e, p in held if p is not None and not p.is_empty]
    if not held:
        return []
    wpolys = []
    for pieces in W.plan([w for w in walls if W.why_not(w) is None]).values():
        for pc in pieces:
            p = Polygon(pc["outer"], pc.get("holes") or [])
            wpolys.append(p if p.is_valid else p.buffer(0))
    wall_u = unary_union(wpolys) if wpolys else None
    # beams drawn by hand meet a few mm off, or stop at a wall's face:
    # closed over 2 cm (as the slab under a frame)
    u = unary_union([p for _e, p in held] + wpolys).buffer(
        0.02, join_style=2).buffer(-0.02, join_style=2)
    out = []
    for g in getattr(u, "geoms", [u]):
        if g.is_empty or g.geom_type != "Polygon":
            continue
        for ring in g.interiors:
            cell = Polygon(ring.coords)
            if cell.area < 0.5:
                continue
            pts = _ccw([(round(p[0], 4), round(p[1], 4)) for p in
                        cell.simplify(0.005).exterior.coords[:-1]])
            if len(pts) < 3:
                continue
            n = len(pts)
            sides = [_what(pts[i], pts[(i + 1) % n], wall_u, held)
                     if math.dist(pts[i], pts[(i + 1) % n]) >= MIN_EDGE
                     else (None, None) for i in range(n)]
            if not any(k == "beam" for k, _e in sides):
                continue                 # a room: the walls' roof has it
            # a short side (a beam's end, a jog) takes its neighbour's
            for i in range(n):
                if sides[i][0] is None:
                    sides[i] = sides[i - 1] if sides[i - 1][0] else \
                        sides[(i + 1) % n]
            dist = [float(e["w"]) if k == "beam" else 0.0
                    for k, e in sides]
            corners = roof_any._offset(pts, dist)
            held_by = [e for k, e in sides if k == "beam"]
            out.append({"corners": [[round(p[0], 4), round(p[1], 4)]
                                    for p in corners],
                        "ow": [[[round(corners[i][0], 4),
                                 round(corners[i][1], 4)],
                                [round(corners[(i + 1) % n][0], 4),
                                 round(corners[(i + 1) % n][1], 4)]]
                               for i, (k, _e) in enumerate(sides)
                               if k == "wall"],
                        "bw": round(max(float(e["w"]) for e in held_by), 4),
                        "zb": round(max(beam_top(e, height)
                                        for e in held_by), 4)})
    return out


def under(r: dict, beams: list[dict], height: float):
    """(zb, bw) of the beams under a roof's sides (their outer face along
    a side, within ``NEAR``) — None when no beam holds it."""
    try:
        from shapely.geometry import LineString, Polygon
    except ImportError:
        return None
    cs = [tuple(p) for p in r.get("corners") or []]
    if len(cs) < 3:
        return None
    try:
        poly = Polygon(cs)
        if not poly.is_valid:
            poly = poly.buffer(0)
    except Exception:  # noqa: BLE001 — a bad outline
        return None
    bands = {}
    got = []
    for e in beams:
        if math.dist(e["a"], e["b"]) < 1e-3:
            continue
        w = round(float(e["w"]), 4)
        # its outer face along a side: its centre line runs half its width
        # inside the outline (± NEAR)
        if w not in bands:
            bands[w] = poly.buffer(-w / 2 + NEAR, join_style=2).difference(
                poly.buffer(-w / 2 - NEAR, join_style=2))
        if bands[w].is_empty:
            continue
        line = LineString(_line(e))
        if line.intersection(bands[w]).length >= max(0.30,
                                                     0.5 * line.length):
            got.append(e)
    if not got:
        return None
    return (round(max(beam_top(e, height) for e in got), 4),
            round(max(float(e["w"]) for e in got), 4))


def wall_sides(corners, walls: list[dict]) -> list:
    """The sides of an outline that stand against a WALL (the house a
    porch leans on): a wall just outside them, at a quarter, the middle
    and three quarters — [[x0, y0], [x1, y1]] each."""
    try:
        from shapely.geometry import Point, Polygon
        from shapely.ops import unary_union
    except ImportError:
        return []
    from . import walls as W
    polys = []
    for pieces in W.plan([w for w in walls if W.why_not(w) is None]).values():
        for pc in pieces:
            p = Polygon(pc["outer"], pc.get("holes") or [])
            polys.append(p if p.is_valid else p.buffer(0))
    if not polys:
        return []
    u = unary_union(polys)
    pts = _ccw([tuple(p) for p in corners])
    n = len(pts)
    out = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        if math.dist(a, b) < MIN_EDGE:
            continue
        nx, ny = _out(a, b)
        hits = sum(u.contains(Point(a[0] + (b[0] - a[0]) * k + nx * 0.03,
                                    a[1] + (b[1] - a[1]) * k + ny * 0.03))
                   for k in (0.25, 0.5, 0.75))
        if hits >= 2:
            out.append([[round(a[0], 4), round(a[1], 4)],
                        [round(b[0], 4), round(b[1], 4)]])
    return out


#: settle's last answers: (roof's corners, its level's beams) → (zb, bw)
_CACHE: dict = {}
#: …and (roof's corners, its level's walls) → its sides against them
_WCACHE: dict = {}


def _wall_key(w):
    return (w.get("kind"), tuple(w.get("a") or ()), tuple(w.get("b") or ()),
            tuple(w.get("m") or ()), tuple(w.get("c") or ()), w.get("r"),
            w.get("t"), w.get("align"), w.get("side"))


def settle(doc: dict) -> None:
    """Every roof ON BEAMS takes the top of the beams under it — moved,
    raised, made deeper since: it follows (read with the document, as the
    owners of the ramps are)."""
    roofs = [e for e in doc.get("structure") or []
             if e.get("type") == "roof" and on_beams(e)]
    if not roofs:
        return
    height = {lv["id"]: float(lv.get("height", 3.0))
              for lv in doc.get("levels") or []}
    beams, walls, cols = {}, {}, {}
    for e in doc.get("structure") or []:
        if e.get("type") == "beam":
            beams.setdefault(e.get("level"), []).append(e)
        elif e.get("type") == "column":
            cols.setdefault(e.get("level"), []).append(e)
    for w in doc.get("walls") or []:
        walls.setdefault(w.get("level"), []).append(w)
    for r in roofs:
        lid = r.get("level")
        mine = beams.get(lid) or []
        key = (lid, height.get(lid), tuple(map(tuple, r["corners"])),
               tuple((tuple(e["a"]), tuple(e["b"]), e.get("m") and
                      tuple(e["m"]), e["w"], e.get("zmode"), e.get("zt"))
                     for e in mine))
        if key not in _CACHE:
            if len(_CACHE) > 256:
                _CACHE.clear()
            _CACHE[key] = under(r, mine, height.get(lid, 3.0))
        got = _CACHE[key]
        if got is not None:
            r["zb"], r["bw"] = got
        # (no beam under it any more: it stays where it last stood)
        # the sides against the house: as its walls stand now
        mw = walls.get(lid) or []
        wkey = (tuple(map(tuple, r["corners"])),
                tuple(_wall_key(w) for w in mw))
        if wkey not in _WCACHE:
            if len(_WCACHE) > 256:
                _WCACHE.clear()
            try:
                _WCACHE[wkey] = wall_sides(r["corners"], mw) if mw else []
            except Exception:  # noqa: BLE001 — as it was
                _WCACHE[wkey] = None
        ow = _WCACHE[wkey]
        if ow is not None:
            if ow:
                r["ow"] = ow
            else:
                r.pop("ow", None)
        # the columns under its eaves: its downpipes go down them
        # (roofdrain — made again on every read; clean() drops it)
        cs = _columns_under(r, cols.get(lid) or [])
        if cs:
            r["_cols"] = cs
        else:
            r.pop("_cols", None)


def _columns_under(r: dict, columns: list[dict]) -> list:
    """The plan outlines of the columns standing under a roof's outline
    (its eaves' beams on them)."""
    if not columns:
        return []
    try:
        from shapely.geometry import Point, Polygon
        from . import structure as S
        poly = Polygon([tuple(p) for p in r["corners"]]).buffer(0.30)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for c in columns:
        try:
            if S.why_not(c) is not None:
                continue
            pts = S.column_outline(c, 0.0)
            if poly.contains(Point(S.column_centre(c))):
                out.append([[round(q[0], 4), round(q[1], 4)] for q in pts])
        except Exception:  # noqa: BLE001 — a column it can't read
            continue
    return out


def clean(e: dict) -> dict:
    """The keys of a roof on beams, read from a file ({} for any other)."""
    out = {}
    if e.get("zmode") != MODE:
        return out
    try:
        out["zb"] = min(max(float(e.get("zb", e.get("zh", 2.5))), 0.3),
                        50.0)
    except (TypeError, ValueError):
        out["zb"] = 2.5
    try:
        out["bw"] = min(max(float(e.get("bw", 0.15)), 0.05), 2.0)
    except (TypeError, ValueError):
        out["bw"] = 0.15
    out["gend"] = gend(e)
    segs = []
    for sg in e.get("ow") or []:
        try:
            (x0, y0), (x1, y1) = sg
            segs.append([[round(float(x0), 4), round(float(y0), 4)],
                         [round(float(x1), 4), round(float(y1), 4)]])
        except (TypeError, ValueError):
            continue
    if segs:
        out["ow"] = segs
    return out


def against(r: dict, c, ux, uy, A: float, B: float) -> set:
    """Which of a rectangle roof's four sides stand against a wall (``ow``)
    — "-x" / "+x" (its ends, along ``ux``), "-y" / "+y" (across): those
    get no overhang, no gable end, no eave wedge."""
    out = set()
    for (x0, y0), (x1, y1) in (r or {}).get("ow") or ():
        mx, my = (x0 + x1) / 2 - c[0], (y0 + y1) / 2 - c[1]
        lx, ly = mx * ux[0] + my * ux[1], mx * uy[0] + my * uy[1]
        if abs(abs(lx) - A) < 0.05 and abs(ly) < B:
            out.add("+x" if lx > 0 else "-x")
        elif abs(abs(ly) - B) < 0.05 and abs(lx) < A:
            out.add("+y" if ly > 0 else "-y")
    return out


# ---- a roof LEANING ON A WALL that is not swept along its ridge ----------
#: the cut this far INTO the wall: its open edge hidden inside it
INTO = 0.02
#: the kinds whose sides against a wall are built by their own sweep
#: (structure: no overhang, no end there) — the others are cut here
SWEPT = ("gable", "shed", "butterfly")


def needs_cut(r: dict) -> bool:
    """A roof with sides against a wall that its own builder does not
    stop there: a hip, a flat, a mansard, a hidden roof, an L / T / U."""
    from . import structure as S
    if not (r or {}).get("ow") or r.get("kind") in ("canopy", "profile"):
        return False
    return not (r.get("kind") in SWEPT and len(r.get("corners") or []) == 4
                and (r.get("kind") != "gable" or S.pitched_plan(r) == "rect"))


def _walls_lines(r: dict):
    """[(point on the wall's face, unit normal OUT of the roof, into the
    wall)] of its sides against a wall."""
    cs = [tuple(p) for p in r["corners"]]
    cx = sum(p[0] for p in cs) / len(cs)
    cy = sum(p[1] for p in cs) / len(cs)
    out = []
    for (x0, y0), (x1, y1) in r.get("ow") or ():
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            continue
        nx, ny = dy / ln, -dx / ln
        if (cx - x0) * nx + (cy - y0) * ny > 0:      # towards the roof
            nx, ny = -nx, -ny
        out.append(((x0, y0), (nx, ny)))
    return out


def _mirrored(r: dict, lines) -> dict:
    """A rectangular HIP leaning on a wall: its outline doubled across the
    wall (mirrored), so it rises to the wall — the porch's «three slopes»
    once cut there."""
    from . import structure as S
    if r.get("kind") != "hip" or S.pitched_plan(r) != "rect":
        return r
    cs = [tuple(p) for p in r["corners"]]
    for (p0, n) in lines:
        far = min(((q[0] - p0[0]) * n[0] + (q[1] - p0[1]) * n[1])
                  for q in cs)                       # (negative: inside)
        # (its corners on the wall go as far beyond it as the roof is deep)
        cs = [(q[0] - n[0] * far, q[1] - n[1] * far)
              if abs((q[0] - p0[0]) * n[0] + (q[1] - p0[1]) * n[1]) < 0.01
              else q for q in cs]
    return dict(r, corners=[list(q) for q in cs])


def _clip_loop(loop, p0, n, h):
    """A planar loop cut by the upright plane n·(p − p0) = h: the part on
    its inner side (Sutherland–Hodgman, one plane)."""
    def d(p):
        return (p[0] - p0[0]) * n[0] + (p[1] - p0[1]) * n[1] - h
    out = []
    m = len(loop)
    for i in range(m):
        a, b = loop[i], loop[(i + 1) % m]
        da, db = d(a), d(b)
        if da <= 0:
            out.append(a)
        if (da < 0 < db) or (db < 0 < da):
            k = da / (da - db)
            out.append(tuple(a[j] + (b[j] - a[j]) * k for j in range(3)))
    clean = []
    for p in out:
        if not clean or math.dist(p, clean[-1]) > 1e-7:
            clean.append(p)
    if len(clean) > 1 and math.dist(clean[0], clean[-1]) <= 1e-7:
        clean.pop()
    return clean if len(clean) >= 3 else None


def cut(faces: list, r: dict) -> list:
    """The roof's faces stopped at the walls it leans on, ``INTO`` the
    wall (its cut edge hidden inside)."""
    lines = _walls_lines(r)
    for p0, n in lines:
        kept = []
        for f in faces:
            lp = _clip_loop([tuple(q) for q in f["loop"]], p0, n, INTO)
            if lp is None:
                continue
            holes = []
            for hl in f.get("holes") or []:
                hc = _clip_loop([tuple(q) for q in hl], p0, n, INTO)
                if hc is not None and len(hc) == len(hl):
                    holes.append(hl)                 # (wholly inside)
            kept.append(dict(f, loop=lp, holes=holes))
        faces = kept
    return faces


def leaning(r: dict, base: float, wall_t: float, build) -> list:
    """A roof that leans on a wall, built (``build``: structure's) whole —
    a hip mirrored across the wall first — and cut at the wall."""
    lines = _walls_lines(r)
    if not lines:
        return build(r, base, wall_t)
    return cut(build(_mirrored(r, lines), base, wall_t), r)
