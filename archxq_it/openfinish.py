# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Doors and windows, batch 1 (his go 2026-10-27, PLANO_PORTAS_JANELAS.md):
their colours, handles, leaf styles, the pivot window and the louvred
sliding window. Pure (no Qt): ``structure`` builds with it, ``model`` keeps
its keys, ``trim.part_of_color`` tells its parts apart.

Keys of an opening record (none of them = as before 2026-10-27):

- ``frame_c``: white | black | bronze | silver | wood — the frame (and a
  window's leaves, a glazed door's leaf frames). White = the old colours.
- ``leaf_c``: wood | white | grey | black — a door's solid leaf.
- ``leaf``: solid | panels | half | glass — a door's leaf (solid = plain).
- ``handle``: none | lever | knob | pull — and ``hw_c``: silver | black |
  bronze. No key: none (D2 — an old house never changes by itself).
- a window: ``op`` "pivot" (basculante, ``pv_panes``: 0 = by its height),
  ``louvred`` (a sliding window with louvres, 3 or 6 leaves — 2 or 4 of
  them louvred). (Not «shutter» / «panes»: a shop window's own.)

Every colour here is told apart from the others (the Material tab reads a
face's part by its colour): a white leaf is not the frame's white.
"""
from __future__ import annotations

import math

#: the frame — white: the old colours (a door's / a window's own)
FRAMES = {"black": (0.11, 0.11, 0.12, 1.0), "bronze": (0.36, 0.27, 0.19, 1.0),
          "silver": (0.72, 0.74, 0.76, 1.0), "wood": (0.50, 0.34, 0.20, 1.0)}
FRAME_KEYS = ("white", "black", "bronze", "silver", "wood")
#: a door's solid leaf — wood: the old one (structure.LEAF_COLOR)
LEAVES = {"white": (0.95, 0.94, 0.90, 1.0), "grey": (0.55, 0.57, 0.60, 1.0),
          "black": (0.16, 0.16, 0.17, 1.0)}
LEAF_KEYS = ("wood", "white", "grey", "black")
#: handles (their own part, «hardware»)
HARDWARE = {"silver": (0.79, 0.80, 0.81, 1.0), "black": (0.07, 0.07, 0.08, 1.0),
            "bronze": (0.46, 0.34, 0.21, 1.0)}
HANDLES = ("none", "lever", "knob", "pull")
#: (six, planks, dutch: 04/11/2026, PLANO_PORTAS_JANELAS_CARTOES.md)
#: (pattern: a frame round a pattern — a cobogó gate, a jali door; P3 D5,
#: 30/11/2026 — its pattern in the record's ``pattern``, Pro)
#: (shaker: one large recessed panel in a wide frame; hpanels: 3 lying
#: panels; vpanels: 2 tall ones — #31 A4, 30/11/2026, Pro)
LEAF_STYLES = ("solid", "panels", "half", "glass", "six", "planks", "dutch",
               "pattern", "shaker", "hpanels", "vpanels")
#: a «Panels» leaf's panels as picked (#31 A4): (columns, rows) — unset:
#: 2 rows, 1 or 2 columns by its width, as ever
PANELS_N = {2: (1, 2), 3: (1, 3), 4: (2, 2), 6: (2, 3)}


def leaf_style(o: dict) -> str:
    """The leaf's style as ``leaf`` builds it: «panels3» for a «Panels»
    leaf of 3 (#31 A4)."""
    s = o.get("leaf") if o.get("leaf") in LEAF_STYLES else "solid"
    if s == "panels" and o.get("leaf_n") in PANELS_N:
        return f"panels{o['leaf_n']}"
    return s
#: a pattern leaf's pattern when its record has none (a card's)
LEAF_PAT_DEFAULT = "cobogo.square"
HANDLE_Z = 1.05          # m over the floor, a door's handle
#: a window's GLAZING BARS, per leaf (0…BARS_MAX each way)
BARS_MAX = 6
BAR_W = 0.016            # m, a bar's face width
#: a TOP LIGHT (bandeira): the pane's least height; what the leaves keep
TOP_MIN, TOP_KEEP_WINDOW, TOP_KEEP_DOOR = 0.15, 0.30, 1.60
#: a casement's leaf, as a share of the window (%): at most
LEAF_SHARE_MAX = 95.0


def bars_of(o: dict) -> tuple:
    """(vertical bars, horizontal bars) a window's glass has."""
    def one(k):
        try:
            return min(max(int(o.get(k) or 0), 0), BARS_MAX)
        except (TypeError, ValueError):
            return 0
    return one("bars_x"), one("bars_z")


def top_light(o: dict) -> float:
    """A top light's height over the leaves, as it can be built (0: none, or
    what would leave too little under it). None on a shop front, a garage
    door, a shape (their own tops)."""
    if o.get("op") in ("shop", "garage") or o.get("top") == "arched" \
            or o.get("shape", "rect") != "rect":
        return 0.0
    try:
        th, h = float(o.get("top_h") or 0.0), float(o["h"])
    except (TypeError, ValueError, KeyError):
        return 0.0
    keep = TOP_KEEP_DOOR if o.get("kind") == "door" else TOP_KEEP_WINDOW
    return th if th >= TOP_MIN and h - th >= keep else 0.0


# ---- SIDELIGHTS (#31, Drazen — 30/11/2026, Pro): fixed glass beside a
# door's leaf, a mullion between. The opening («w») is the whole unit; the
# leaf is what the sidelights leave — adding them keeps the leaf's width and
# the opening grows (ui._door_sides_grown)
SIDES = ("none", "left", "right", "both")
SIDE_W_MIN, SIDE_W_MAX, SIDE_W_DEFAULT = 0.25, 1.00, 0.40
SIDE_N_MAX = 4
SIDE_KICK_MAX = 0.90
#: the leaf's clear width (between its jambs) a sidelight never eats into
#: (a 0.60 door's)
LEAF_MIN = 0.50
#: a TOP LIGHT's panes (#31 A2): «aligned» — a bar over each mullion (its
#: sidelights', a pair's meeting line) — or 1…TOP_N_MAX equal ones
TOP_N_MAX = 4
#: the GLASS (#31 A3, 30/11/2026): see-through, «opaque» (shown «Frosted»:
#: the same pane, its right name — an old file reads the same) or a TINT,
#: the curtain wall's colours (Pro)
GLASS_KEYS = ("clear", "opaque", "grey", "bronze", "green")
GLASS_TINTS = {"grey": (0.45, 0.48, 0.50, 0.38),
               "bronze": (0.55, 0.45, 0.35, 0.35),
               "green": (0.45, 0.66, 0.60, 0.32)}


def top_n(o: dict):
    """A top light's panes: «aligned» or 1…TOP_N_MAX — unset: aligned
    over a door's sidelights, else one."""
    v = o.get("top_n")
    if v == "aligned":
        return "aligned"
    if v in (None, "") and o.get("kind", "door") == "door" \
            and any(_wanted_sides(o)):
        return "aligned"
    try:
        k = int(v or 1)
    except (TypeError, ValueError):
        k = 1
    return min(max(k, 1), TOP_N_MAX)


def top_bars(o: dict, a: float, b: float, f: float) -> list:
    """The bars splitting a top light a..b (its glass between the jambs),
    [(s0, s1)…] left to right — none: one pane."""
    v = top_n(o)
    if v == "aligned":
        out = []
        lw, rw = sides_of(o, f) if o.get("kind", "door") == "door" \
            else (0.0, 0.0)
        la, lb = a, b
        if lw:
            out.append((a + lw, a + lw + f))
            la = a + lw + f
        if rw:
            out.append((b - rw - f, b - rw))
            lb = b - rw - f
        if o.get("kind", "door") == "door" \
                and (o.get("op") or "swing") == "swing" \
                and int(o.get("leaves", 1) or 1) == 2:
            m = (la + lb) / 2                 # over a pair's meeting line
            out.append((m - f / 2, m + f / 2))
        return sorted(out)
    k = v
    if k <= 1 or (b - a - (k - 1) * f) / k < 0.10:
        return []
    pw = (b - a - (k - 1) * f) / k
    return [(a + i * pw + (i - 1) * f, a + i * (pw + f))
            for i in range(1, k)]


def sided(o: dict) -> bool:
    """A door that takes sidelights: a swing door (one leaf or two, square
    top) or a glazed sliding one — not a garage door, a shopfront, an
    arched door, a pocket door or a sliding one running into the wall."""
    op = o.get("op") or "swing"
    if op == "swing":
        return o.get("top", "square") != "arched"
    return op == "sliding" and o.get("leaf") == "glass"


def side_width(o: dict) -> float:
    try:
        w = float(o.get("side_w") or SIDE_W_DEFAULT)
    except (TypeError, ValueError):
        w = SIDE_W_DEFAULT
    return min(max(w, SIDE_W_MIN), SIDE_W_MAX)


def side_panes(o: dict) -> int:
    try:
        k = int(o.get("side_n") or 1)
    except (TypeError, ValueError):
        k = 1
    return min(max(k, 1), SIDE_N_MAX)


def side_kick(o: dict) -> float:
    """A sidelight's solid base under its glass (0: just its frame)."""
    try:
        k = float(o.get("side_kick") or 0.0)
    except (TypeError, ValueError):
        k = 0.0
    return min(max(k, 0.0), SIDE_KICK_MAX)


def _wanted_sides(o: dict) -> tuple:
    s = o.get("side")
    if s not in SIDES[1:] or not sided(o):
        return 0.0, 0.0
    w = side_width(o)
    return (w if s in ("left", "both") else 0.0,
            w if s in ("right", "both") else 0.0)


def sides_of(o: dict, f: float) -> tuple:
    """(left, right) sidelight glass widths AS BUILT — 0: none. ``f``: the
    frame's face width (a jamb, a mullion). None where the leaf would be
    narrower than LEAF_MIN (an opening made narrow after)."""
    if o.get("kind", "door") != "door":
        return 0.0, 0.0
    lw, rw = _wanted_sides(o)
    if not (lw or rw):
        return 0.0, 0.0
    try:
        w = float(o["w"])
    except (TypeError, ValueError, KeyError):
        return 0.0, 0.0
    leaf = w - 2 * f - (lw + f if lw else 0.0) - (rw + f if rw else 0.0)
    return (lw, rw) if leaf >= LEAF_MIN - 1e-6 else (0.0, 0.0)


def side_room(o: dict, f: float, built: bool = False) -> tuple:
    """What the sidelights take of the opening on each side (glass +
    mullion) — as built, or as asked (``built`` False)."""
    lw, rw = sides_of(o, f) if built else _wanted_sides(o)
    return (lw + f if lw else 0.0, rw + f if rw else 0.0)


def leaf_shares(o: dict, k: int) -> list:
    """A casement's leaves, each one's share of the window (0…1; 0: it
    shares what the others leave)."""
    out = []
    for i in range(k):
        try:
            v = float(o.get(f"lw{i + 1}") or 0.0)
        except (TypeError, ValueError):
            v = 0.0
        out.append(min(max(v, 0.0), LEAF_SHARE_MAX) / 100.0)
    return out


def _rgb(c) -> tuple:
    return tuple(round(v, 3) for v in (c or (0, 0, 0))[:3])


def part_of_color(color) -> str | None:
    """«leaf» / «hardware» for a colour of this module, else None."""
    c = _rgb(color)
    if any(c == _rgb(v) for v in LEAVES.values()):
        return "leaf"
    if any(c == _rgb(v) for v in HARDWARE.values()):
        return "hardware"
    return None


def frame_rgb(o: dict, default):
    return FRAMES.get(o.get("frame_c"), default)


def leaf_rgb(o: dict, default):
    return LEAVES.get(o.get("leaf_c"), default)


def hw_rgb(o: dict):
    return HARDWARE.get(o.get("hw_c"), HARDWARE["silver"])


def handle_of(o: dict) -> str:
    h = o.get("handle")
    return h if h in HANDLES else "none"


def keys_of(o: dict) -> dict:
    """The keys of this module a record keeps — clean; none when unset."""
    out = {}
    if o.get("frame_c") in FRAME_KEYS and o["frame_c"] != "white":
        out["frame_c"] = o["frame_c"]
    if o.get("kind") == "door":
        if o.get("leaf_c") in LEAF_KEYS and o["leaf_c"] != "wood":
            out["leaf_c"] = o["leaf_c"]
        if o.get("handle") in HANDLES:
            out["handle"] = o["handle"]
    elif o.get("kind") == "window" and o.get("op") == "casement" \
            and o.get("handle") in ("none", "lever"):
        out["handle"] = o["handle"]
    if out.get("handle", "none") != "none" and o.get("hw_c") in HARDWARE:
        out["hw_c"] = o["hw_c"]
    if o.get("kind") == "window" and o.get("op") == "sliding" \
            and o.get("louvred") is True:
        out["louvred"] = True
    if o.get("kind") == "window" and o.get("op") == "pivot":
        p = pivot_count(o)
        if p:
            out["pv_panes"] = p
    # bars on the glass, a top light, a casement's leaf widths (04/11/2026)
    if o.get("kind") == "window" and o.get("op") not in ("awning", "pivot",
                                                         "shop") \
            and o.get("louvred") is not True:
        bx, bz = bars_of(o)
        if bx:
            out["bars_x"] = bx
        if bz:
            out["bars_z"] = bz
    if o.get("kind") in ("door", "window"):
        try:
            th = round(float(o.get("top_h") or 0.0), 3)
        except (TypeError, ValueError):
            th = 0.0
        if th > 0.0 and o.get("op") not in ("shop", "garage"):
            out["top_h"] = th
            v = o.get("top_n")                # its panes (#31 A2)
            if v == "aligned":
                out["top_n"] = v
            elif isinstance(v, (int, float)) and not isinstance(v, bool) \
                    and 1 <= int(v) <= TOP_N_MAX:
                out["top_n"] = int(v)
    if o.get("kind") == "door" and o.get("leaf") == "panels" \
            and o.get("leaf_n") in PANELS_N:     # its panels (#31 A4)
        out["leaf_n"] = o["leaf_n"]
    if o.get("kind") == "door" and o.get("side") in SIDES[1:] \
            and sided(o):                  # its sidelights (#31)
        out["side"] = o["side"]
        out["side_w"] = round(side_width(o), 3)
        if side_panes(o) > 1:
            out["side_n"] = side_panes(o)
        if side_kick(o) > 0.0:
            out["side_kick"] = round(side_kick(o), 3)
    if o.get("kind") == "window" and o.get("op") == "casement":
        for i in range(1, 7):
            try:
                v = float(o.get(f"lw{i}") or 0.0)
            except (TypeError, ValueError):
                v = 0.0
            if v > 0.0:
                out[f"lw{i}"] = round(min(v, LEAF_SHARE_MAX), 2)
    return out


def pivot_count(o: dict) -> int:
    """A pivot window's panes as set (2–8), 0 = by its height."""
    try:
        p = int(o.get("pv_panes") or 0)
    except (TypeError, ValueError):
        return 0
    return min(max(p, 2), 8) if p else 0


# ---- the parts ------------------------------------------------------------------------
def handle(F, s, c_face, side: float, zh: float, kind: str, color,
           small: bool = False) -> list:
    """A handle on a leaf's face: ``F`` the leaf's frame (``structure._Frame``
    — s along the leaf, c across it), ``s`` where along, ``c_face`` the
    face's c, ``side`` ±1 (which way out of that face), ``zh`` its height.
    Lever: a rosette and a bar towards the hinge (−s); knob: an octagon;
    pull: a bar on two posts. Each part 1 mm into what it stands on."""
    from .structure import _sz_prism
    if kind not in ("lever", "knob", "pull"):
        return []
    k = 0.7 if small else 1.0

    def C(d0, d1):                       # out of the face, sorted
        a, b = c_face + side * d0, c_face + side * d1
        return min(a, b), max(a, b)
    out = []
    if kind == "lever":
        r0, r1 = C(-0.001, 0.008 * k)
        out += F(s - 0.016 * k, s + 0.016 * k, r0, r1, zh - 0.07 * k,
                 zh + 0.07 * k, color)
        b0, b1 = C(0.007 * k, 0.022 * k)
        out += F(s - 0.13 * k, s + 0.012 * k, b0, b1, zh - 0.009 * k,
                 zh + 0.009 * k, color)
    elif kind == "knob":
        r = 0.028
        pts = [(s + r * math.cos(math.pi * j / 4 + math.pi / 8),
                zh + r * math.sin(math.pi * j / 4 + math.pi / 8))
               for j in range(8)]
        c0, c1 = C(-0.001, 0.055)
        out += _sz_prism(F.p0, F.u, F.n, pts, c0, c1, color)
    else:                                   # a pull bar on two posts
        hh = 0.20 if not small else 0.12
        for z in (zh - hh + 0.03, zh + hh - 0.03):
            p0, p1 = C(-0.001, 0.041)
            out += F(s - 0.006, s + 0.006, p0, p1, z - 0.006, z + 0.006,
                     color)
        b0, b1 = C(0.040, 0.058)
        out += F(s - 0.0125, s + 0.0125, b0, b1, zh - hh, zh + hh, color)
    return out


def leaf_pat(o: dict) -> dict | None:
    """A door's leaf PATTERN as built (P3 D5): its record's ``pattern``, or
    the default one — None: not a pattern leaf."""
    if o.get("leaf") != "pattern":
        return None
    p = o.get("pattern")
    return dict(p) if isinstance(p, dict) and p.get("id") \
        else {"id": LEAF_PAT_DEFAULT}


def leaf(F, a, b, c0, c1, za, zb, style: str, color, glass_color,
         pat: dict | None = None) -> list:
    """A door's SOLID leaf a..b × c0..c1 × za..zb in frame ``F``: plain (a
    box), PANELS (raised 4 mm on each face, 1 mm into the leaf — 2 rows, 1
    or 2 columns), HALF glass (the top half a glass pane in a timber
    frame) or a PATTERN (``pat``) in a frame."""
    if style == "pattern":
        return _pattern_leaf(F, a, b, c0, c1, za, zb, color, pat)
    if style == "half":
        H, m = zb - za, min(0.12, (b - a) / 4)
        g0, g1 = za + H * 0.48, zb - m
        cm = (c0 + c1) / 2
        return (F(a, b, c0, c1, za, g0, color)
                + F(a, b, c0, c1, g1, zb, color)
                + F(a, a + m, c0, c1, g0, g1, color)
                + F(b - m, b, c0, c1, g0, g1, color)
                + F(a + m - 0.005, b - m + 0.005, cm - 0.004, cm + 0.004,
                    g0 - 0.005, g1 + 0.005, glass_color))
    if style == "dutch":
        return _dutch(F, a, b, c0, c1, za, zb, color)
    if style == "shaker":
        return _shaker(F, a, b, c0, c1, za, zb, color)
    k = 0
    if style.startswith("panels") and style[6:].isdigit():
        k, style = int(style[6:]), "panels"
    if style == "planks":
        return _planks(F, a, b, c0, c1, za, zb, color)
    out = F(a, b, c0, c1, za, zb, color)
    if style not in ("panels", "six", "hpanels", "vpanels"):
        return out
    W, H = b - a, zb - za
    m = min(0.11, W / 5)
    cols = 2 if W > 0.70 or style == "six" else 1
    pw = (W - m * (cols + 1)) / cols
    mid = za + H * 0.42                     # the lock rail
    rows = ((za + m * 1.6, mid - m / 2), (mid + m / 2, zb - m))
    if style == "six":                      # 3 rows: small over tall
        z1 = za + H * 0.33
        z2 = za + H * 0.68
        rows = ((za + m * 1.2, z1 - m / 2), (z1 + m / 2, z2 - m / 2),
                (z2 + m / 2, zb - m))
    grid = {"hpanels": (1, 3), "vpanels": (2, 1)}.get(style) \
        or PANELS_N.get(k)
    if grid:                                # (#31 A4)
        cols, nr = grid
        pw = (W - m * (cols + 1)) / cols
        z0, z1 = za + m * 1.6, zb - m
        ph = (z1 - z0 - m * (nr - 1)) / nr
        rows = tuple((z0 + j * (ph + m), z0 + j * (ph + m) + ph)
                     for j in range(nr))
    for i in range(cols):
        s0 = a + m + i * (pw + m)
        for z0, z1 in rows:
            out += F(s0, s0 + pw, c1 - 0.001, c1 + 0.004, z0, z1, color)
            out += F(s0, s0 + pw, c0 - 0.004, c0 + 0.001, z0, z1, color)
    return out


def _pattern_leaf(F, a, b, c0, c1, za, zb, color, pat) -> list:
    """A PATTERN leaf (P3 D5, 30/11/2026 — a cobogó gate, a jali door, a
    screen door): stiles and rails round a pattern panel, the bottom rail
    the taller; the panel in the clear between them, 1 mm into them, a
    little thinner than the leaf (centred). The Lite (no patterns), or a
    pattern unknown: a thin plain panel there."""
    W, H = b - a, zb - za
    m = min(0.07, W / 6, H / 8)
    mb = min(m * 1.6, H / 6)
    out = (F(a, a + m, c0, c1, za, zb, color)
           + F(b - m, b, c0, c1, za, zb, color)
           + F(a + m - 0.001, b - m + 0.001, c0, c1, za, za + mb, color)
           + F(a + m - 0.001, b - m + 0.001, c0, c1, zb - m, zb, color))
    s0, s1, z0, z1 = a + m - 0.001, b - m + 0.001, za + mb - 0.001, \
        zb - m + 0.001
    if s1 - s0 < 0.02 or z1 - z0 < 0.02:
        return out
    cm, ht = (c0 + c1) / 2, (c1 - c0) * 0.30
    got = []
    try:
        from . import patterns as PT
        from . import patternwall as PW
        from shapely.geometry import box
        rec = PW.clean(dict(pat or {"id": LEAF_PAT_DEFAULT}))
        if rec is None or PT.get(rec["id"]) is None:
            rec = PW.clean({"id": LEAF_PAT_DEFAULT})
        if rec is not None and PT.get(rec["id"]) is not None:
            sol = PW.solid({"pattern": rec}, box(s0, z0, s1, z1),
                           origin=(s0, z0), cells=[(s0, s1, z0, z1)])
            p0, u, n = F.p0, F.u, F.n

            def P(s, c, z):
                return (p0[0] + u[0] * s + n[0] * c,
                        p0[1] + u[1] * s + n[1] * c, z)

            def out_dir(ds, dz, dc):
                return (u[0] * ds + n[0] * dc, u[1] * ds + n[1] * dc, dz)
            got = PT.tile_faces(sol, P, out_dir, cm - ht, cm + ht,
                                tuple(rec.get("color") or color))
    except ImportError:                 # (the Lite: no patterns)
        got = []
    if not got:
        got = F(s0, s1, cm - 0.004, cm + 0.004, z0, z1, color)
    return out + got


def _shaker(F, a, b, c0, c1, za, zb, color) -> list:
    """SHAKER (#31 A4): one large panel recessed 6 mm on each face, in a
    wide frame — its rails and stiles the leaf's whole depth."""
    W = b - a
    m = min(0.14, W / 4)
    mb = min(m * 1.5, (zb - za) / 4)
    r = min(0.006, (c1 - c0) / 4)
    return (F(a, a + m, c0, c1, za, zb, color)
            + F(b - m, b, c0, c1, za, zb, color)
            + F(a + m, b - m, c0, c1, za, za + mb, color)
            + F(a + m, b - m, c0, c1, zb - m, zb, color)
            + F(a + m, b - m, c0 + r, c1 - r, za + mb, zb - m, color))


def _dutch(F, a, b, c0, c1, za, zb, color) -> list:
    """A DUTCH door: two halves a little apart, a shelf on the lower one's
    top (its top 1 mm under the upper half's foot: no shared face)."""
    zm = za + (zb - za) * 0.50
    return (F(a, b, c0, c1, za, zm - 0.003, color)
            + F(a, b, c0, c1, zm + 0.003, zb, color)
            + F(a - 0.002, b + 0.002, c0 - 0.03, c1 + 0.03, zm - 0.03,
                zm + 0.002, color))


def _planks(F, a, b, c0, c1, za, zb, color) -> list:
    """A PLANK door (ledged and braced): boards standing 3 mm proud of the
    leaf with a groove between them; on the back, three ledges and two
    diagonals rising from the hinge's side."""
    from .structure import _mbox
    W, H = b - a, zb - za
    k = max(3, round(W / 0.12))
    pw = W / k
    out = F(a, b, c0, c1, za, zb, color)
    for i in range(k):
        out += F(a + i * pw + 0.003, a + (i + 1) * pw - 0.003, c1 - 0.001,
                 c1 + 0.003, za + 0.001, zb - 0.001, color)
    ld0, ld1 = c0 - 0.016, c0 + 0.001
    zs = (za + H * 0.10, za + H * 0.50, za + H * 0.90)
    lh = 0.05
    for z in zs:
        out += F(a + 0.012, b - 0.012, ld0, ld1, z - lh, z + lh, color)
    # the braces run ledge to ledge, 3 mm less deep (never in the ledges' face)
    p0, u, n = F.p0, F.u, F.n
    for z_lo, z_hi in ((zs[0], zs[1]), (zs[1], zs[2])):
        s0, s1 = a + 0.07, b - 0.07
        z0, z1 = z_lo + lh, z_hi - lh
        ln = math.hypot(s1 - s0, z1 - z0)
        cs, sn = (s1 - s0) / ln, (z1 - z0) / ln

        def M(t, c, w, s0=s0, z0=z0, cs=cs, sn=sn):
            ss, zz = s0 + t * cs - w * sn, z0 + t * sn + w * cs
            return (p0[0] + u[0] * ss + n[0] * c, p0[1] + u[1] * ss + n[1] * c,
                    zz)
        out += _mbox(M, 0.0, ln, c0 - 0.013, c0 + 0.001, -0.04, 0.04, color)
    return out


def bars(p0, u, n, sa, sb, za, zb, cm: float, nx: int, nz: int, color) -> list:
    """GLAZING BARS on a pane sa..sb × za..zb, its middle at ``cm``: the
    upright ones 1 mm deeper than the cross ones (no shared face), their
    ends 1 mm in what holds them."""
    from .structure import _box
    out = []
    for i in range(nx):
        s = sa + (sb - sa) * (i + 1) / (nx + 1)
        out.append(_box(p0, u, n, s - BAR_W / 2, s + BAR_W / 2, cm - 0.009,
                        cm + 0.009, za - 0.001, zb + 0.001, color))
    for i in range(nz):
        z = za + (zb - za) * (i + 1) / (nz + 1)
        out.append(_box(p0, u, n, sa - 0.001, sb + 0.001, cm - 0.008,
                        cm + 0.008, z - BAR_W / 2, z + BAR_W / 2, color))
    return out


def pivot_panes(o, p0, u, n, a, b, za, zb, out_sign: float, opn: float,
                frame_color, glass_color) -> list:
    """A PIVOT window (basculante): horizontal panes, each turning on a
    horizontal axis at its middle — its bottom out — up to 60°. Each: a
    slim bar top and bottom, the glass between (1 mm into them)."""
    from .structure import _mbox
    H = zb - za
    k = pivot_count(o) or min(max(round(H / 0.28), 2), 8)
    ph = H / k
    th = opn * math.radians(60)
    bar, d = min(0.02, ph / 5), 0.012
    out = []
    for i in range(k):
        zc = za + ph * (i + 0.5)

        def M(s, c, t, zc=zc):
            # t up the pane from its axis; c across; turned about the axis
            cc = c * math.cos(th) - t * math.sin(th) * out_sign
            zz = zc + t * math.cos(th) + c * math.sin(th) * out_sign
            return (p0[0] + u[0] * s + n[0] * cc, p0[1] + u[1] * s + n[1] * cc,
                    zz)
        h = ph / 2 - 0.003
        out += _mbox(M, a, b, -d, d, h - bar, h, frame_color)
        out += _mbox(M, a, b, -d, d, -h, -h + bar, frame_color)
        out += _mbox(M, a + 0.003, b - 0.003, -0.003, 0.003, -h + bar - 0.001,
                     h - bar + 0.001, glass_color)
    return out


#: a louvred sliding window: its 3 tracks (y: + = OUT), leaf depth
TRACKS = {"A": (0.0125, 0.0315), "B": (-0.0095, 0.0095),
          "C": (-0.0315, -0.0125)}
SLAT_W, SLAT_T, SLAT_TILT, SLAT_STEP = 0.045, 0.003, math.radians(20), 0.04


def _louvred(p0, u, n, out_sign, a, b, y0, y1, za, zb, color) -> list:
    """A louvred leaf: its frame (stiles, rails) and slats tilted 20°, 4 cm
    apart, overlapping 2 mm (closed, as on site) — each slat's ends 1 mm in
    the stiles. The leaf's whole depth y0..y1 (out from the wall's middle)."""
    from .structure import _box, _mbox, ALU
    f = min(ALU, (b - a) / 4, (zb - za) / 6)
    c0, c1 = sorted((out_sign * y0, out_sign * y1))
    out = (_box(p0, u, n, a, a + f, c0, c1, za, zb, color)
           + _box(p0, u, n, b - f, b, c0, c1, za, zb, color)
           + _box(p0, u, n, a + f, b - f, c0, c1, za, za + f, color)
           + _box(p0, u, n, a + f, b - f, c0, c1, zb - f, zb, color))
    ym = (y0 + y1) / 2
    lo, hi = za + f, zb - f
    k = max(1, int((hi - lo) / SLAT_STEP))
    step = (hi - lo) / k
    cs, sn = math.cos(SLAT_TILT), math.sin(SLAT_TILT)
    for j in range(k):
        zc = lo + step * (j + 0.5)

        def M(s, w, t, zc=zc):
            # w across the slat's width (up, tilted: its top leans IN), t
            # its thickness
            yy = ym - w * sn + t * cs
            zz = zc + w * cs + t * sn
            cc = out_sign * yy
            return (p0[0] + u[0] * s + n[0] * cc, p0[1] + u[1] * s + n[1] * cc,
                    zz)
        out += _mbox(M, a + f - 0.001, b - f + 0.001, -SLAT_W / 2, SLAT_W / 2,
                     -SLAT_T / 2, SLAT_T / 2, color)
    return out


def louvred_window(o, p0, u, n, out_sign: float, a, b, za, zb, opn: float,
                   frame_color) -> list:
    """A SLIDING window with LOUVRES (the Brazilian veneziana): 3 leaves —
    2 louvred outside, 1 glass inside — or 6 (4 + 2). Open: the louvres
    slide over each other (3: the right one left; 6: the middle two out),
    the glass stays closed behind."""
    from .structure import _leaf
    lap, gap = 0.05, 0.0015
    six = int(o.get("leaves") or 3) >= 6
    out = []

    def gl(sa, sb):
        c0, c1 = sorted((out_sign * TRACKS["C"][0], out_sign * TRACKS["C"][1]))
        return _leaf(p0, u, n, sa, sb, c0, c1, za, zb, True, frame_color)
    m = (a + b) / 2
    if not six:
        run = (m - a) * opn
        out += _louvred(p0, u, n, out_sign, a, m + lap, *TRACKS["B"], za, zb,
                        frame_color)
        out += _louvred(p0, u, n, out_sign, m - lap - run, b - run,
                        *TRACKS["A"], za, zb, frame_color)
        out += gl(m - lap, b)
        return out
    q = (b - a) / 4
    run = q * opn
    out += _louvred(p0, u, n, out_sign, a, a + q + lap, *TRACKS["B"], za, zb,
                    frame_color)
    out += _louvred(p0, u, n, out_sign, b - q - lap, b, *TRACKS["B"], za, zb,
                    frame_color)
    out += _louvred(p0, u, n, out_sign, a + q - lap - run, m - gap - run,
                    *TRACKS["A"], za, zb, frame_color)
    out += _louvred(p0, u, n, out_sign, m + gap + run, b - q + lap + run,
                    *TRACKS["A"], za, zb, frame_color)
    out += gl(a, m - gap) + gl(m + gap, b)
    return out
