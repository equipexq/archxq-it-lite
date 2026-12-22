# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The LIBRARY — the «intermediate step» between picking a tool and drawing.

His design, approved 2026-10-08 («maravilhoso… vende»): the right strip
(ArchXQ's tray tab) opens on the library of the element being drawn —
TYPE cards with pictures on top (a stair Straight / L / U, a door Swing /
Sliding / Arched…), PART chips below (the leaves, the hinge, the railing…).
The library says WHAT; the sizes stay in the options bar (HOW MUCH). It is
never a compulsory step: the last type used is already marked — whoever
knows what they want just draws. An element selected: its type is marked,
another card SWAPS it (one Ctrl+Z). «soon» items are greyed: the library
is meant to grow, and the user should see it.

``CATALOG``: per element key, its types and parts; each type / part
choice is a dict of the element's OPTIONS (ui's ``*_opts``) — and, through
``REC_KEYS``, of its records. ``LibraryPanel``: the widget. Pictures are
drawn here, in the icons' spirit (light ink, the host's orange).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QSlider, QToolButton, QToolTip,
                               QVBoxLayout, QWidget)

from . import ceilings as CE
from . import edition
from . import favourites as FV
from . import markets as MK
from . import profiles as PF
from . import paving as _PV
from . import roofprofile as _RPF

INK = QColor("#d6d9dd")
DIM = QColor("#6b7178")
ACCENT = QColor("#e8742c")
PX = 96


@dataclass(frozen=True)
class Type:
    key: str
    label: str
    pic: str                      # a picture of PICS
    set: dict | None              # the options it sets; None = «soon»
    tip: str = ""
    #: options it also sets for the NEXT one drawn (nothing selected) —
    #: never matched to mark the card (a shopfront's sizes)
    init: dict | None = None


@dataclass(frozen=True)
class Part:
    key: str                      # the option it sets
    label: str
    choices: tuple                # (value, label) or (value, label, "soon")
    show: object = None           # fn(opts) → shown?
    kind: str = "chips"           # chips | slider (0…1, live while dragged)
    #                               | size (a measure: bar + its field)
    size: tuple = ()              # size: (min, max, step, default)
    snaps: tuple = ()             # size: the usual sizes it is pulled to
    unit: str = "m"               # size: "m" | "%"
    also: tuple = ()              # size: ((key, value), …) set with it
    shift: float = 0.0            # size: shown = the option + shift (an
    #                               opening's edge, not its centre)
    tip: str = ""
    dflt: object = None           # chips: fn(opts) → the value shown while
    #                               unset (else the first choice)
    window: bool = False          # only in the element's own window
    icons: tuple = ()             # icons: each choice's icon (icons.py),
    #                               in the choices' order — else a window
    #                               shape's picture (26/11/2026: Paving)


@dataclass(frozen=True)
class Shelf:
    title: str
    types: tuple
    parts: tuple = field(default_factory=tuple)


#: the roofs that can be glass (roofglass.KINDS — kept here, the library
#: imports nothing of the roofs')
_GLASS_KINDS = ("flat", "shed", "gable", "hip", "butterfly")
#: …and metal sheets (roofmetal.KINDS, R3 lot 4)
_METAL_KINDS = ("gable", "hip", "shed", "butterfly", "mansard")


def _glass(o) -> bool:
    """A glass roof (R2, 05/12/2026): its glass parts shown — a profile
    roof's (R3) when a slope of it is glass or panels."""
    if o.get("kind") == "profile":
        from . import roofprofile as RPF
        return RPF.uses_glass(o)
    return o.get("cover") == "glass" and o.get("kind") in _GLASS_KINDS


def _canopy(o) -> bool:
    """A CANOPY (PLANO_TELHADOS_2 R4 — canopy.py, Pro): its own parts, none
    of a roof's."""
    return o.get("kind") == "canopy"


def _roof_only(o) -> bool:
    return o.get("kind") != "canopy"


#: a canopy's usual support for each covering (canopy.BY_COVER)
_CANOPY_SUP = {"slab": "cantilever", "glass": "rods", "metal": "brackets",
               "slats": "posts"}

#: the CANOPY cards (R4, Pro): on a wall's face — on the ground, a pergola
_CANOPY_TYPES = () if edition.lite() else (
    Type("c_slab", "Concrete canopy", "canopy_slab",
         {"kind": "canopy", "ccov": "slab"},
         "A concrete slab off the wall, over a door — click the wall where "
         "it starts, then where it ends",
         init={"csup": "cantilever", "cslope": 2.0}),
    Type("c_glass", "Glass canopy", "canopy_glass",
         {"kind": "canopy", "ccov": "glass"},
         "Glass on a steel frame, hung from the wall on tie rods",
         init={"csup": "rods", "cslope": 5.0}),
    Type("c_metal", "Metal awning", "canopy_metal",
         {"kind": "canopy", "ccov": "metal"},
         "Metal sheets on a steel frame, on knee braces",
         init={"csup": "brackets", "cslope": 10.0}),
    Type("c_pergola", "Pergola", "canopy_slats",
         {"kind": "canopy", "ccov": "slats"},
         "Timber slats on beams and posts — on a wall, or drawn as a "
         "rectangle on the ground: four posts",
         init={"csup": "posts", "cslope": 0.0}))


def _eaves(o) -> bool:
    """A roof with EAVES (R6, 05/12/2026): a gutter hangs along them — a
    hidden roof has its own, a butterfly drains at its valley's ends, a
    flat one behind a parapet through it (roofdrain.drain_kind)."""
    k = o.get("kind")
    if k == "canopy":
        return False
    return k not in ("hidden", "butterfly") and not (
        k == "flat" and float(o.get("parapet", 0.0) or 0.0) > 1e-6)


def _gutter_on(o) -> bool:
    return _eaves(o) and o.get("gtr") in ("half", "box")


def _drains(o) -> bool:
    """Its downpipes' parts: with a gutter, or on a roof without eaves."""
    if o.get("kind") == "canopy":
        return False
    return _gutter_on(o) or not _eaves(o)


def _dp_default(o) -> str:
    return "auto" if _gutter_on(o) else "none"


def _one_leaf(o) -> bool:
    if _shop(o):
        return o.get("shop_door", "double") == "single"
    if _garage(o):
        return False
    if o.get("op") == "sliding":
        # (3+ glazed panes: the middle ones open — no side to pick)
        from .structure import door_leaves
        return door_leaves(o) <= 2
    return int(o.get("leaves", 1) or 1) == 1


def _glass_sliding(o) -> bool:
    """A glazed sliding door: 1, 2, 3, 4 or 6 leaves (21/11/2026)."""
    return o.get("op") == "sliding" and o.get("leaf") == "glass"


def _plain_not_glass(o) -> bool:
    # (a pocket door: one leaf — two run into the wall as Sliding double)
    from .structure import door_pocket
    return _plain_door(o) and not _glass_sliding(o) and not door_pocket(o)


def _door_pocket(p) -> None:
    """A pocket door (support #114, 22/11/2026): its leaf half run into the
    wall (cardpics.door_pocket)."""
    from . import cardpics as CP
    CP.door_pocket(p)


def _shop(o) -> bool:
    return o.get("op") == "shop"


def _drape_double(o) -> bool:
    return o.get("kind") == "double"


def _drape_cloth(o) -> bool:
    """A curtain, not a blind (interior.BLINDS)."""
    from . import interior as IN
    return not IN.is_blind(o) and not IN.is_drop(o)


def _drape_wall(o) -> bool:
    """Hung from the wall or the ceiling, drawn aside: a curtain, a
    vertical blind, a panel track."""
    from . import interior as IN
    return not IN.is_blind(o) and o.get("kind") != "cafe"


def _drape_along(o) -> bool:
    """Along a wall (C4), not a window's."""
    from . import interior as IN
    return IN.span_of(o) != "window"


def single_window(kind: str) -> bool:
    """A blind, a café curtain: never along a wall."""
    return not _drape_wall({"kind": kind})


def _drape_blind(o) -> bool:
    from . import interior as IN
    return IN.is_blind(o)


def _drape_is(*kinds):
    return lambda o: o.get("kind") in kinds


def _drape_rod(o) -> bool:
    from . import interior as IN
    return _drape_cloth(o) and IN.rail_of(o) == "rod"


def _drape_rail(o) -> bool:
    """A track or a rod, as one likes: not a wave, not the rings."""
    from . import interior as IN
    return _drape_cloth(o) and o.get("kind") != "cafe" \
        and IN.head_of(o) in ("pinch", "box", "inverted", "pencil")


def _drape_box(o) -> str:
    from . import interior as IN
    return IN.pelmet_of(o)


#: what comes with a model's card, not with the cloth: its hardware
_DRAPE_FITTINGS = ("rail", "track", "finial", "pelmet", "top", "above",
                   "bottom", "leaves", "ext", "boxh", "boxc", "cassette",
                   "slat", "tilt", "ladder")


def drape_fittings(old: dict, kind: str) -> dict:
    """A curtain made another model: the rod, the track, where it hangs of
    the new one — what was changed by hand stays as it is (its fabric, its
    opening, its sizes always)."""
    by = {t.set["kind"]: t.init or {} for t in CATALOG["drapery"].types}
    was, new = by.get(old.get("kind"), {}), by.get(kind, {})
    from . import interior as IN
    return {k: new[k] for k in _DRAPE_FITTINGS
            if k in new and (k not in was or k == "above"
                             or IN.opt(old, k) == was[k])
            and not (k == "above" and IN.opt(old, "top") == "above")}


#: the headings (model._DRAPE_HEADS)
DRAPE_HEADS = (("wave", "Wave"), ("pinch", "Pinch pleat"),
               ("box", "Box pleat"), ("inverted", "Inverted pleat"),
               ("pencil", "Pencil pleat"), ("eyelet", "Eyelet"),
               ("pocket", "Rod pocket"), ("tab", "Tab top"))


def _drape_types() -> tuple:
    """The curtains' cards: the headings, then the sets."""
    def t(key, label, tip, **init):
        return Type(key, label, "drape_" + key, {"kind": key}, tip,
                    init=dict({"opened": 0.30, "color": "linen",
                               "cloth": "opaque", "track": "white",
                               "rail": "track", "top": "ceiling",
                               "pelmet": "none", "head": "auto",
                               "finial": "ball", "leaves": "auto",
                               "bottom": "floor", "ext": 0.20, "boxh": 0.18,
                               "boxc": "white"}, **init))
    rod = {"rail": "rod", "top": "above", "above": 0.18}
    return (
        t("wave", "Wave", "One even wave on a ceiling track, to the floor"),
        t("pinch", "Pinch pleat", "Three small folds sewn together at each "
          "pleat, on a rod with rings — or on a track", track="brass",
          color="sand", **rod),
        t("box", "Box pleat", "Flat pleats standing out, at even steps",
          color="green"),
        t("inverted", "Inverted pleat", "A flat top, the pleats turned to "
          "the back", color="grey"),
        t("pencil", "Pencil pleat", "Small gathers side by side along the "
          "top", color="rose"),
        t("eyelet", "Eyelet", "Metal rings in the cloth, the rod through "
          "them", track="black", color="teal", finial="cap", **rod),
        t("pocket", "Rod pocket", "The rod inside the cloth's hem, gathered "
          "on it", track="bronze", color="terracotta", **rod),
        t("tab", "Tab top", "Loops of the same cloth over the rod",
          track="wood", color="linen", **rod),
        t("sheer", "Sheer", "A voile alone: daylight comes in, the view "
          "stays out", color="white", opened=0.0),
        t("blackout", "Blackout", "A thick cloth that keeps the light out",
          color="charcoal", opened=0.15),
        t("double", "Sheer + blackout", "Two curtains on two tracks: a "
          "sheer one and a blackout, each opened on its own",
          color="blue", scolor="white", opened=0.55, sopen=0.0,
          sheer="front"),
        t("boxed", "With a box", "A pelmet box before the track: the top of "
          "the curtain hidden", boxc="white", color="sand"),
        t("tied", "Tied back", "Closed at its top, drawn to each side by a "
          "tie", color="wine", track="brass", **rod),
        t("cafe", "Café", "Over the window's lower half only, on a small rod",
          color="white", track="brass", opened=0.10, ext=0.05))


def _blind_types() -> tuple:
    """The blinds' cards (C3 — blinds.py)."""
    def t(key, label, tip, **init):
        return Type(key, label, "drape_" + key, {"kind": key}, tip,
                    init=dict({"opened": 0.35, "color": "white",
                               "cloth": "opaque", "track": "white",
                               "cassette": "none", "units": "auto",
                               "boxh": 0.08, "boxc": "fabric",
                               "mount": "auto"}, **init))
    wall = {"ext": 0.10, "leaves": "one", "pelmet": "box", "top": "above",
            "above": 0.12, "bottom": "sill", "boxh": 0.10}
    return (
        t("roller", "Roller blind", "It rolls up on a tube — inside the "
          "window's reveal when it fits, else on the wall", track="silver"),
        t("dual", "Day and night", "One cloth of bands, opaque and sheer: "
          "slid one past the other, it lets light in or shuts it out",
          color="linen", tilt=0.8, track="silver"),
        t("roman", "Roman blind", "A flat cloth that goes up in deep folds",
          color="sand", opened=0.45),
        t("venetian", "Wood blind", "Wooden slats on ladders: turned "
          "for the light, piled up on the bottom bar", slatc="honey",
          slat=0.05, tilt=0.75, cassette="box", ladder="tape",
          opened=0.30),
        t("alu", "Metal blind", "Thin curved slats of metal",
          slatc="silver", slat=0.025, tilt=0.75, opened=0.30),
        t("honeycomb", "Honeycomb", "Cells of cloth one over the other, "
          "that close as it goes up", color="linen", cloth="sheer"),
        t("vertical", "Vertical blind", "Vanes from a rail, a bead chain "
          "from foot to foot: they turn, then gather to a side",
          color="sand", slat=0.127, tilt=0.15, opened=0.0, **wall),
        t("panel", "Panel track", "Flat panels sliding one before the "
          "other — for a wide glass door", color="linen", opened=0.45,
          **dict(wall, pelmet="none", top="ceiling", bottom="floor")),
        t("shutters", "Shutters", "Framed leaves with louvres, folding to "
          "the sides", slatc="white", slat=0.089, tilt=0.75, opened=0.0))




#: a curtain's fabrics (model._DRAPE_COLORS, interior.COLORS)
DRAPE_COLORS = (("white", "White"), ("linen", "Linen"), ("sand", "Sand"),
                ("grey", "Grey"), ("charcoal", "Charcoal"),
                ("blue", "Blue"), ("teal", "Teal"), ("green", "Green"),
                ("mustard", "Mustard"), ("terracotta", "Terracotta"),
                ("rose", "Rose"), ("wine", "Wine"))

#: the slats' and the shutters' (model._DRAPE_CHOICES, interior.SLATS)
SLAT_COLORS = (("white", "White"), ("ivory", "Ivory"), ("silver", "Silver"),
               ("grey", "Grey"), ("charcoal", "Charcoal"),
               ("black", "Black"), ("birch", "Birch"), ("oak", "Oak"),
               ("honey", "Honey"), ("cherry", "Cherry"),
               ("walnut", "Walnut"), ("wenge", "Wenge"))

#: the open grids (glazing.OPEN_KINDS — no Qt import here)
GRID_OPEN = ("square", "diamond", "lattice", "vslats", "hslats", "bars")

#: a RAISED FLOOR's cards (#32, Sept — 01/12/2026, Pro): (key, the ground
#: floor's finished floor over the HIGHEST ground under its outside walls,
#: label, tip) — the Footing's library; the foundation walls go down to the
#: ground by themselves (raised.py)
RAISED_CARDS = (
    ("0", 0.0, "On the ground",
     "The ground floor on the ground, as a house always was: no foundation "
     "walls"),
    ("15", 0.15, "15 cm",
     "The ground floor 15 cm over the ground — a step at the door; the "
     "foundation walls go down to the ground by themselves"),
    ("30", 0.30, "30 cm",
     "The ground floor 30 cm over the ground (two steps) — the foundation "
     "walls go down to the ground by themselves"),
    ("45", 0.45, "45 cm",
     "The ground floor 45 cm over the ground — the foundation walls go down "
     "to the ground by themselves"),
    ("60", 0.60, "60 cm",
     "The ground floor 60 cm over the ground (room under it for the pipes) "
     "— the foundation walls go down to the ground by themselves"),
    ("90", 0.90, "90 cm",
     "The ground floor 90 cm over the ground (a porch with steps) — the "
     "foundation walls go down to the ground by themselves"))


def _grid_open_kind(o) -> str:
    """An open grid's kind ("" for a glass one)."""
    k = o.get("kind")
    return k if k in GRID_OPEN else ""


def _not_shop(o) -> bool:
    return not _shop(o)


def _garage(o) -> bool:
    return o.get("op") == "garage"


def _opens_sides(o) -> bool:
    """The door's «Opens» shows (structure.door_opens_sides)."""
    from .structure import door_opens_sides
    return door_opens_sides(o)


def _plain_door(o) -> bool:
    """A door with leaves of its own — not a shopfront, not a garage door."""
    return not _shop(o) and not _garage(o)


def _sided(o) -> bool:
    """A door that takes SIDELIGHTS (#31, openfinish.sided)."""
    from .openfinish import sided
    return _plain_door(o) and sided(o)


def _has_sides(o) -> bool:
    return _sided(o) and o.get("side", "none") != "none"


def _panels_shown(o) -> int:
    """A «Panels» leaf's count while unset: 2 rows, 2 columns over 0.70
    of leaf (openfinish.leaf)."""
    from .openfinish import side_room
    w = _num(o.get("w")) - 0.10 - sum(side_room(dict(o, kind="door"), 0.05))
    if int(o.get("leaves", 1) or 1) == 2:
        w /= 2
    return 4 if w > 0.70 else 2


def _num(v) -> float:
    try:
        return float(v or 0.0)
    except (TypeError, ValueError):
        return 0.0


#: the plain walls' cards (PLANO_PAREDE_CAIXILHO.md, Part 1 — his ask,
#: 11/11/2026): key, label, thickness, look (materials.WALL_LOOKS), tip
WALL_CARDS = (
    ("masonry25", "Masonry 25", 0.25, "render",
     "A 25 cm masonry wall, rendered and painted a light colour"),
    ("concrete15", "Concrete 15", 0.15, "concrete",
     "A 15 cm wall of exposed concrete"),
    ("concrete20", "Concrete 20", 0.20, "concrete",
     "A 20 cm wall of exposed concrete"),
    ("brick", "Exposed brick", 0.11, "brick",
     "A half-brick wall (11 cm), the bricks seen"),
    ("cblock", "Concrete block", 0.14, "block",
     "A 14 cm wall of concrete blocks, the blocks seen"),
    ("boards_v", "Vertical boards", 0.05, "boards_v",
     "Vertical timber boards with battens over the joints (5 cm)"),
    ("boards_h", "Horizontal boards", 0.05, "boards_h",
     "Horizontal timber lap siding (5 cm)"),
    ("glass_block", "Glass block", 0.10, "glass_block",
     "A 10 cm wall of glass blocks"),
)
#: a grid wall's thickness (its frame's depth)
GW_T = 0.10
#: the grid walls' cards (gridwall.MODELS): model, label, tip
GRID_CARDS = (
    ("industrial", "Grid wall — Industrial",
     "A frame between the columns, under the beam: an opaque panel at the "
     "foot, a band of awning windows, glass over it — one line along the "
     "whole front, each bay between columns fills itself"),
    ("full", "Grid wall — Full grid",
     "A frame between the columns, under the beam: all glass, in a grid "
     "of panes — one line along the whole front"),
    ("office", "Grid wall — Office band",
     "A frame between the columns, under the beam: an opaque sill panel "
     "and glass from it to the head — one line along the whole front"),
    ("storefront", "Grid wall — Storefront",
     "A shop's front: glass, a double door in the middle of each bay and a light over it — up to the wall's own height"),
    ("living", "Grid wall — Living room",
     "A living room's glass wall: fixed glass at the ends, sliding doors between them, down to the floor"),
    ("partition", "Grid wall — Glass partition",
     "A glass partition indoors, with its glass door and a light over it"),
    ("vent", "Grid wall — Sliding and louvre",
     "Each row its own: a low row of fixed glass, a row of sliding windows with no mullions, a louvre over them"),
    # (P3 D4, 30/11/2026: a cell of a pattern)
    ("jali", "Grid wall — Patterned panels",
     "A frame between the columns, under the beam: a cobogó panel in each "
     "pane, an opaque panel at the foot — the pattern is picked in the "
     "wall's Cells tab"),
    # (#31 B3, 30/11/2026: the transoms staggered)
    ("staggered", "Grid wall — Staggered",
     "Narrow panes, the transoms high and low in turn — move one with its "
     "grip, right-click to add or delete one"),
    ("staggered_panels", "Grid wall — Staggered panels",
     "Narrow panes, an opaque panel at the foot of each, high and low in "
     "turn"),
)

#: a column's ready styles: key, label, section, base, capital, tip
COLUMN_ORDERS = (
    ("round_tuscan", "Round — Tuscan", "round", "tuscan", "tuscan",
     "A round column with a Tuscan base and capital"),
    ("round_doric", "Round — Doric", "round", "doric", "doric",
     "A round column with a Doric base and capital"),
    ("round_attic", "Round — Attic", "round", "attic", "tuscan",
     "A round column on an Attic base"),
    ("round_empire", "Round — Empire", "round", "plinth", "empire",
     "A round column with a flared capital"),
    ("round_pedestal", "Round — pedestal", "round", "pedestal", "doric",
     "A round column on a tall pedestal"),
    ("sq_tuscan", "Square — Tuscan", "rect", "tuscan", "tuscan",
     "A square column with a Tuscan base and capital"),
    ("sq_doric", "Square — Doric", "rect", "doric", "doric",
     "A square column with a Doric base and capital"),
    ("sq_attic", "Square — Attic", "rect", "attic", "tuscan",
     "A square column on an Attic base"),
    ("sq_deco", "Square — Art Deco", "rect", "stepped", "stepped",
     "A square column with stepped ends"),
    ("sq_pedestal", "Square — pedestal", "rect", "pedestal", "doric",
     "A square column on a tall pedestal"),
)


#: a beam's ready sections: key, label, section, width, depth, flange, web,
#: tip (its flange and web then edited on its window's Shape tab)
BEAM_SECTIONS = (
    ("bL", "L beam", "L", 0.30, 0.50, 0.15, 0.15,
     "An L beam, 30 × 50: a ledge at its foot on one side, for the slab "
     "to sit on"),
    ("bT", "T beam", "T", 0.60, 0.50, 0.12, 0.20,
     "A T beam, 60 × 50: its flange at the top, its web under it"),
    ("binvT", "Inverted T", "invT", 0.40, 0.50, 0.15, 0.20,
     "An inverted T beam, 40 × 50: a ledge each side at its foot"),
    ("bI", "I / H beam", "I", 0.30, 0.60, 0.10, 0.10,
     "An I (H) beam, 30 × 60: a flange at its top and at its foot"),
    ("bU", "U beam", "U", 0.30, 0.50, 0.10, 0.10,
     "A U (channel) beam, 30 × 50: a flange at its top and at its foot, "
     "its web on one side"),
)


#: a column's ready sections: key, label, what (sectionlib: a concrete one
#: with its width and depth, or a steel table's name), tip — the rest of the
#: tables, the arms' thickness and any other outline: its window's Shape tab
COLUMN_SECTIONS = (
    ("cL", "L column", ("L", 0.40, 0.40),
     "An L column, 40 × 40, its arms 15 cm — for a corner"),
    ("cT", "T column", ("T", 0.45, 0.40),
     "A T column, 45 × 40, its arms 15 cm — where a wall meets another"),
    ("cX", "Cross column", ("cross", 0.45, 0.45),
     "A cross column, 45 × 45, its arms 15 cm — where walls cross"),
    ("cIPE200", "IPE 200", "IPE 200", "Steel, 100 × 200 mm — EN 10365"),
    ("cIPE300", "IPE 300", "IPE 300", "Steel, 150 × 300 mm — EN 10365"),
    ("cHEA200", "HEA 200", "HEA 200", "Steel, 200 × 190 mm — EN 10365"),
    ("cHEA300", "HEA 300", "HEA 300", "Steel, 300 × 290 mm — EN 10365"),
    ("cHEB200", "HEB 200", "HEB 200", "Steel, 200 × 200 mm — EN 10365"),
    ("cHEB300", "HEB 300", "HEB 300", "Steel, 300 × 300 mm — EN 10365"),
)


def column_prof(what) -> dict:
    """A card's section: its corners and curves, centred."""
    from . import sectionlib as SL
    return SL.steel(what) if isinstance(what, str) \
        else SL.ready(what[0], what[1], what[2])[0]


def _column_set(what) -> dict:
    from . import sectionshape as SS
    r = SS.to_record({"type": "column", "x": 0.0, "y": 0.0},
                     column_prof(what))
    return {"section": "poly", "pts": r["pts"], "curves": r.get("curves"),
            "w": r["w"], "d": r["d"], "cbase": "none", "ccap": "none"}


_PVH = _PV.HOW_CHOICES


def _SURR_GO(now: str) -> Part:
    """«Surroundings»: Street or Paving — the chips that change the tool
    (26/11/2026: the street had the shelf alone)."""
    return Part("_go", "Surroundings", (("street", "Street"),
                                        ("paving", "Paving")),
                dflt=lambda _o: now,
                tip="Street: asphalt, curbs, sidewalks round the plot. "
                    "Paving: a path, a sidewalk round the house, a deck, "
                    "gravel, a flower bed — on the ground of the plot")


def _size(key, label, lo, hi, step, default, snaps=(), show=None, unit="m",
          also=(), tip="", window=False) -> Part:
    """A measure dragged on a bar, its field beside it (his idea,
    2026-10-10: the spin boxes' arrows are fiddly)."""
    return Part(key, label, (), show, "size", (lo, hi, step, default),
                tuple(snaps), unit, tuple(also), tip=tip,
                window=window)


#: a feet / inches document: the bars' usual sizes, in INCHES, per (shelf,
#: measure) — what an American builder reaches for (3'0" × 6'8" doors, 42"
#: guards…). Others: the metric ones rounded to the inch.
IMPERIAL_SNAPS = {
    ("door", "w"): (24, 28, 30, 32, 36, 48, 60, 72),
    ("door", "h"): (80, 84, 96),
    ("window", "w"): (24, 36, 48, 60, 72),
    ("window", "h"): (24, 36, 48, 60, 72),
    ("window", "sill"): (24, 30, 36, 42),
    ("wall", "cw_s"): (48, 60),
    ("stair", "w"): (36, 42, 48),
    ("stair", "landing"): (36, 42, 48),
    ("stair", "tread"): (10, 11, 12),
    ("ramp", "w"): (36, 48, 60, 120),
    ("ramp", "landing"): (60,),
    ("guard", "h"): (36, 42),
    ("guard", "t"): (4, 6, 8),
    ("guard", "wall_h"): (12, 18, 24),
    ("guard", "gap_w"): (36,),
    ("guard", "step_h"): (4, 6, 8),
    ("street", "w"): (240, 288, 360),
    ("street", "walk"): (60, 72, 96),
    ("street", "curb"): (4, 6, 8),
    ("glazing", "op_w"): (36, 48, 60),
    ("glazing", "op_h"): (48, 80, 84),
    ("glazing", "op_sill"): (0, 36, 42),
}


def parse_measure(s: str, unit: str = "m",
                  most: float | None = None) -> float | None:
    """A typed measure: «0,85» / «0.85 m» / «85 cm» / «850 mm» — a bare
    number over 10 read as centimetres (nobody means an 85 m door);
    «%» for a slope. None: not a number.

    ``most``: the most the field takes, in metres (audit 20/11/2026, #3 —
    a road's «12» is 12 m, not 12 cm): a bare number over 10 is read as
    centimetres only when it CANNOT be metres there (over ``most``).

    A LENGTH in a document kept in mm / feet-inches (IngeTrazo 0.5.8 asks
    the units of every new document) — or typed with ' / ": read as the
    host's value box reads it, a bare number in the document's unit
    («3000» = 3 m in a mm document, not 30 m)."""
    if unit in ("m", "len"):
        from . import compat
        raw = (s or "").strip()
        if compat.doc_length_unit() != "m" or "'" in raw or '"' in raw:
            v = compat.parse_host_length(raw)
            if v is not None:
                return v
    t = (s or "").strip().lower().replace(",", ".").replace(" ", "")
    k = 1.0
    for suf, f in (("mm", 0.001), ("cm", 0.01), ("m", 1.0), ("%", 1.0),
                   ("°", 1.0)):
        if t.endswith(suf):
            t, k = t[:-len(suf)], f
            break
    else:
        k = None
    try:
        v = float(t)
    except ValueError:
        return None
    if unit == "m" and k is None and v > 10 \
            and not (most is not None and v <= most + 1e-9):
        k = 0.01
    return v * (k or 1.0)


def _turning(o) -> bool:
    return o.get("shape") in ("L", "U")


def _railed(o) -> bool:
    return (o.get("railing") or "none") != "none"


#: a stair's / ramp's way through the slab above (a customer's ask,
#: 2026-10-13): «None» keeps the slab whole — a hole is then drawn by hand
CUT_PART = Part("cut", "Opening in the slab",
                ((True, "Auto"), (False, "None")))
#: where the click is on the first step's edge (ramps.ANCHORS) — it was in
#: the window only (his ask, 2026-10-22: «in the right panel too»)
ANCHOR_PART = Part("anchor", "Insert at",
                   (("left", "Left corner"), ("centre", "Middle"),
                    ("right", "Right corner")))

#: a stair's / ramp's railing (railings.py) — Pro: "pro" chips are greyed
#: in the Lite
RAILING_PARTS = (
    Part("railing", "Railing", (("none", "None"),
                                ("handrail", "Handrail", "pro"),
                                ("steel", "Steel", "pro"),
                                ("glass", "Glass", "pro"),
                                ("wall", "Low wall", "pro"))),
    Part("rail_sides", "Sides (looking up)",
         (("auto", "Auto"), ("both", "Both"), ("left", "Left"),
          ("right", "Right")), _railed),
    Part("rail_infill", "Infill", (("vertical", "Balusters"),
                                   ("bars", "Bars"), ("cables", "Cables")),
         lambda o: o.get("railing") == "steel"),
    # the clear gap between balusters / bars (his ask, 2026-10-18: fewer of
    # them — a lighter model)
    _size("rail_clear", "Gap between bars", 0.05, 0.30, 0.01, 0.11,
          (0.11, 0.15, 0.20, 0.25),
          lambda o: o.get("railing") == "steel",
          tip="The clear gap between balusters (or bars, cables) — 11 cm "
              "is the most NBR 14718 allows where people can fall; wider: "
              "fewer bars, a lighter model"),
    Part("rail_fix", "Glass fixing", (("posts", "On posts"),
                                      ("frameless", "Frameless")),
         lambda o: o.get("railing") == "glass"),
    Part("rail_profile", "Handrail", (("round", "Round"),
                                      ("square", "Square")),
         lambda o: _railed(o) and (o.get("railing") != "wall"
                                   or bool(o.get("rail_wall_top")))),
    Part("rail_wall_top", "Handrail on top of the low wall", ((False, "No"),
                                                   (True, "On top")),
         lambda o: o.get("railing") == "wall"),
    # the guard round the hole upstairs — off for a stair outside the
    # house, arriving at a balcony / a terrace (his test, 2026-10-10)
    Part("rail_floor", "Guard round the floor opening",
         ((True, "On"), (False, "Off")), _railed))

DOOR_SIZES = (
    _size("w", "Width", 0.50, 4.00, 0.05, 0.90,
          (0.60, 0.70, 0.80, 0.90, 1.00, 1.20, 1.60, 2.00, 2.40),
          _plain_door),
    _size("h", "Height", 1.80, 3.00, 0.05, 2.10, (2.10, 2.20, 2.40),
          _plain_door))
#: a GARAGE door (Badis, 2026-10-18): its kind and its sizes
GARAGE_PARTS = (
    Part("garage", "Kind", (("sectional", "Sectional"),
                            ("rollup", "Roll-up"),
                            ("tilt", "Up-and-over")), _garage),
    Part("gfinish", "Finish", (("steel", "Steel"), ("white", "White"),
                               ("anthracite", "Anthracite"),
                               ("wood", "Wood")), _garage),
    Part("gwin", "Windows", ((False, "None"), (True, "A row on top")),
         lambda o: _garage(o) and o.get("garage", "sectional") != "rollup"),
    _size("w", "Width", 2.00, 6.00, 0.05, 2.60,
          (2.40, 2.60, 3.00, 5.00), _garage),
    _size("h", "Height", 1.90, 3.50, 0.05, 2.20, (2.10, 2.20, 2.40),
          _garage))
GARAGE_INIT = {"w": 2.60, "h": 2.20}
#: a door's sizes again, when the next one drawn was a shopfront
DOOR_INIT = {"w": 0.90, "h": 2.10}
#: a SHOPFRONT (shopfront.py, 2026-10-11): the whole shop's front
SHOP_PARTS = (
    Part("shop_door", "Door", (("double", "2 leaves"), ("single", "1 leaf"),
                               ("sliding", "Sliding")), _shop),
    Part("door_at", "Door at", (("left", "Left"), ("centre", "Centre"),
                                ("right", "Right")), _shop),
    Part("shop_in", "Opens", ((False, "Out (to the street)"),
                              (True, "In")),
         lambda o: _shop(o) and o.get("shop_door", "double") != "sliding"),
    Part("transom", "Over the door", ((True, "Glass"), (False, "Panel")),
         _shop),
    Part("shutter", "Roll-up shutter", ((False, "No"), (True, "Yes")),
         _shop),
    Part("sign", "Sign band", ((False, "No"), (True, "Yes")), _shop),
    _size("w", "Width", 1.50, 12.00, 0.05, 4.00, (3.00, 4.00, 5.00, 6.00),
          _shop),
    _size("h", "Height", 2.20, 4.50, 0.05, 2.70, (2.60, 2.70, 3.00), _shop),
    _size("dh", "Door height", 2.00, 3.00, 0.05, 2.20, (2.10, 2.20, 2.40),
          _shop),
    _size("base", "Base under the glass", 0.0, 0.60, 0.05, 0.0,
          (0.0, 0.20, 0.40), _shop))
WINDOW_SIZES = (
    _size("w", "Width", 0.30, 4.00, 0.05, 1.20,
          (0.60, 0.80, 1.00, 1.20, 1.50, 2.00), _not_shop),
    _size("h", "Height", 0.30, 2.50, 0.05, 1.20,
          (0.60, 1.00, 1.20, 1.50, 2.10), _not_shop),
    _size("sill", "Sill", 0.00, 2.20, 0.05, 1.00, (0.90, 1.00, 1.10, 1.60)))
#: an empty Opening's sizes (László #117, 23/11/2026): from the floor at
#: first, as tall as a door or more
VOID_SIZES = (
    _size("w", "Width", 0.30, 4.00, 0.05, 1.00,
          (0.60, 0.80, 0.90, 1.00, 1.20, 1.50, 2.00)),
    _size("h", "Height", 0.30, 3.00, 0.05, 2.10,
          (0.60, 1.00, 1.20, 1.50, 2.10, 2.40)),
    _size("sill", "Sill", 0.00, 2.20, 0.05, 0.0, (0.0, 0.90, 1.00, 1.10)))
#: a window's sizes again, when the next one drawn was a shop window
WINDOW_INIT = {"w": 1.20, "h": 1.20, "sill": 1.00}
#: the panes see-through or OPAQUE (his ask, 2026-10-14: IngeTrazo has no
#: reflections and shows the lines behind any see-through glass — an opaque
#: pane reads as glass at a distance)
#: …«Frosted» since #31 A3 (30/11/2026: the same pane, its right name), and
#: TINTED ones — the curtain wall's (Pro)
GLASS_CHOICES = (("clear", "See-through"), ("opaque", "Frosted"),
                 ("grey", "Grey", "pro"), ("bronze", "Bronze", "pro"),
                 ("green", "Green", "pro"))
GLASS_PART = Part("glass", "Glass", GLASS_CHOICES)


def _door_has_glass(o) -> bool:
    """A door with glass: a glazed / half-glass leaf, a shopfront, its
    sidelights, a top light, an arch's half-round light. (Not «_door_glass»:
    that is the card's picture further down, which took the name over —
    01/12/2026.)"""
    if o.get("leaf") in ("glass", "half") or o.get("op") == "shop":
        return True
    if not _plain_door(o):
        return False
    try:
        top = float(o.get("top_h") or 0.0) > 0.0
    except (TypeError, ValueError):
        top = False
    return top or o.get("top") == "arched" or _has_sides(o)


DOOR_GLASS_PART = Part("glass", "Glass", GLASS_CHOICES, _door_has_glass)
#: doors & windows, batch 1 (openfinish.py, his go 2026-10-27): the leaf's
#: style, a handle, the colours. A record without them: as before
FRAME_COLOURS = (("white", "White"), ("black", "Black"), ("bronze", "Bronze"),
                 ("silver", "Silver"), ("wood", "Wood"))
HARDWARE_PART = Part("hw_c", "Handle colour", (("silver", "Silver"),
                                               ("black", "Black"),
                                               ("bronze", "Bronze")),
                     lambda o: o.get("handle", "none") != "none"
                     and _plain_door(o))


def _solid_leaf(o) -> bool:
    return _plain_door(o) and o.get("leaf", "solid") != "glass"


DOOR_FINISH_PARTS = (
    Part("leaf", "Leaf", (("solid", "Plain"), ("panels", "Panels"),
                          ("six", "6 panels"), ("half", "Half glass"),
                          ("glass", "Glass"), ("planks", "Planks"),
                          ("dutch", "Dutch"), ("pattern", "Pattern", "pro"),
                          ("shaker", "Shaker", "pro"),
                          ("hpanels", "Horizontal panels", "pro"),
                          ("vpanels", "Vertical panels", "pro")),
         _plain_door, tip="Glass on a swing door: a french door · Pattern: "
                          "a frame round a pattern — pick it with Tools ▸ "
                          "Patterns, a click on the door"),
    _size("top_h", "Top light", 0.0, 1.20, 0.05, 0.0, (0.30, 0.40, 0.50),
          lambda o: _plain_door(o) and o.get("top", "square") == "square",
          tip="A fixed glass pane over the door, a bar between (0: none)"),
    Part("leaf_n", "Panel count", ((2, "2", "pro"), (3, "3", "pro"),
                              (4, "4", "pro"), (6, "6", "pro")),
         lambda o: _plain_door(o) and o.get("leaf") == "panels",
         dflt=_panels_shown),
    Part("top_n", "Top light panes", ((1, "One"),
                                       ("aligned", "Aligned", "pro"),
                                       (2, "2", "pro"), (3, "3", "pro"),
                                       (4, "4", "pro")),
         lambda o: _plain_door(o) and o.get("top", "square") == "square"
         and _num(o.get("top_h")) > 0.0,
         tip="Aligned: a bar over each mullion (the sidelights', a pair's "
             "middle)",
         dflt=lambda o: "aligned" if _has_sides(o) else 1),
    # SIDELIGHTS (#31, Drazen — 30/11/2026, Pro)
    Part("side", "Sidelights", (("none", "None"), ("left", "Left", "pro"),
                                ("right", "Right", "pro"),
                                ("both", "Both", "pro")), _sided,
         tip="Fixed glass beside the door, a mullion between — the leaf "
             "keeps its width, the opening grows"),
    _size("side_w", "Sidelight width", 0.25, 1.00, 0.05, 0.40,
          (0.30, 0.40, 0.50, 0.60), _has_sides),
    Part("side_n", "Sidelight panes", ((1, "1"), (2, "2"), (3, "3"),
                                       (4, "4")), _has_sides),
    _size("side_kick", "Sidelight base", 0.0, 0.90, 0.05, 0.0,
          (0.0, 0.20, 0.40), _has_sides,
          tip="A solid base under the sidelight's glass (0: just its "
              "frame)"),
    Part("handle", "Handle", (("none", "None"), ("lever", "Lever"),
                              ("knob", "Knob"), ("pull", "Pull bar")),
         _plain_door),
    HARDWARE_PART,
    Part("leaf_c", "Leaf colour", (("wood", "Wood"), ("white", "White"),
                                   ("grey", "Grey"), ("black", "Black")),
         _solid_leaf),
    Part("frame_c", "Frame colour", FRAME_COLOURS, _plain_door))


def _win_op(*ops):
    return lambda o: o.get("op") in ops


def _trimmed(o) -> bool:
    return o.get("trim", "none") != "none"


def _stone(o) -> bool:
    return o.get("sill_k", "none") == "stone" and not _shop(o)


#: a stone sill's side (trim.aired): the open air's, or the other one
SIDE_TIP = ("Outside: the face that looks at the open air. Inside: the "
            "other face")
#: TRIM round a door / window and a STONE SILL under a window (trim.py,
#: his ask 2026-10-19: the façades' finish — each part its own material)
TRIM_PARTS = (
    Part("trim", "Trim", (("none", "None"), ("out", "Outside"),
                          ("in", "Inside"), ("both", "Both sides")),
         tip="A moulding round the opening, standing out of the wall"),
    _size("trim_w", "Trim width", 0.02, 0.40, 0.01, 0.08,
          (0.05, 0.08, 0.10, 0.15), _trimmed,
          tip="The moulding's face width"),
    _size("trim_d", "Trim projection", 0.005, 0.15, 0.005, 0.03,
          (0.02, 0.03, 0.05), _trimmed,
          tip="How far it stands out of the wall's face"))
SILL_PARTS = (
    Part("sill_k", "Stone sill", (("none", "None"), ("stone", "Stone")),
         _not_shop, tip="The stone under the window, outside"),
    Part("sill_side", "Sill side", (("out", "Outside"), ("in", "Inside")),
         _stone, tip=SIDE_TIP),
    _size("sill_d", "Sill projection", 0.0, 0.20, 0.01, 0.04,
          (0.03, 0.04, 0.05), _stone,
          tip="How far it stands out past the wall's face (or the trim's)"),
    _size("sill_t", "Sill thickness", 0.01, 0.12, 0.005, 0.03,
          (0.02, 0.03, 0.05), _stone),
    _size("sill_x", "Sill past the sides", 0.0, 0.20, 0.01, 0.03,
          (0.0, 0.03, 0.05), _stone,
          tip="How far it runs past the opening (or the trim) on each side"))


#: a window's SHAPE (shapes.py, PLANO_ABERTURAS_FORMA.md — 2026-10-31): the
#: option «oshape» (a window's «shape» is how it is drawn), its record's
#: «shape»; a card's leaves stay in an arch's rectangle
SHAPE_CHOICES = (("rect", "Rectangle"), ("round_arch", "Round arch"),
                 ("round_top", "Rounded top"),
                 ("seg_arch", "Segmental arch"), ("pointed", "Pointed arch"),
                 ("pentagon", "Gable top"), ("trapezoid", "Trapezoid"),
                 ("triangle", "Triangle"), ("circle", "Circle"),
                 ("oval", "Oval"))


def _shaped(*shapes):
    return lambda o: not _shop(o) and o.get("oshape", "rect") in shapes


SHAPE_PARTS = (
    Part("oshape", "Shape", SHAPE_CHOICES, _not_shop, kind="icons",
         tip="The arches and the gable keep the leaves in their rectangle, "
             "a fixed light over them; the others are fixed glass"),
    _size("rise", "Rise", 0.05, 2.00, 0.01, 0.30, (0.20, 0.30, 0.40, 0.60),
          _shaped("seg_arch", "pointed", "pentagon", "round_top"),
          tip="How high its top rises over its sides (Rounded top: its "
              "corners' radius)"),
    _size("top_w", "Top width", 0.05, 4.00, 0.05, 0.60, (0.40, 0.60, 0.80),
          _shaped("trapezoid"), tip="Its top's width, centred"))


def shape_changes(v: str, opts: dict) -> dict:
    """A shape picked: with ITS rise / top width for the window's width
    (the bar would show the last shape's)."""
    from . import shapes as SH
    w = float(opts.get("w", 1.2) or 1.2)
    ch = {"oshape": v}
    if v in SH.RISE:
        ch["rise"] = round(SH.RISE[v] * w, 2)
    if v == "trapezoid":
        ch["top_w"] = round(w / 2, 2)
    return ch


def shape_icon(s: str, px: int = 30, on: bool = False) -> QIcon:
    """The shape's outline, drawn in its box (the rectangle: the box)."""
    from . import shapes as SH
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(ACCENT if on else INK, 1.6))
    m, w, h = 5, px - 10, px - 10
    o = {"kind": "window", "shape": s, "pos": 0.5,
         "w": 0.7 if s == "oval" else 1.0, "h": 1.0, "sill": 0.0}
    o.update(SH.clean(o))
    if s == "pentagon":
        o["rise"] = 0.35
    loop = SH.outline(o, 0.0, steps=16) or [(0, 0), (1, 0), (1, 1), (0, 1)]
    path = QPainterPath()
    for i, (x, z) in enumerate(loop):
        q = QPointF(m + x * w, m + (1 - z) * h)
        path.moveTo(q) if i == 0 else path.lineTo(q)
    path.closeSubpath()
    p.drawPath(path)
    p.end()
    return QIcon(pm)


#: a GRID's trim and sill — its HOST's (the Opening or the window it
#: fills; trim.HOST): his ask 2026-10-28, «the trim on every opening»
def _in_hole(o) -> bool:
    return o.get("place", "void") != "free"


def _host_trimmed(o) -> bool:
    return _in_hole(o) and o.get("op_trim", "none") != "none"


def _host_sill_ok(o) -> bool:
    return _in_hole(o) and float(o.get("op_sill", 0.0) or 0.0) > 1e-6


def _host_stone(o) -> bool:
    return _host_sill_ok(o) and o.get("op_sill_k", "none") == "stone"


GRID_TRIM_PARTS = (
    Part("op_trim", "Trim", (("none", "None"), ("out", "Outside"),
                             ("in", "Inside"), ("both", "Both sides")),
         _in_hole,
         tip="A moulding round its opening, standing out of the wall"),
    _size("op_trim_w", "Trim width", 0.02, 0.40, 0.01, 0.08,
          (0.05, 0.08, 0.10, 0.15), _host_trimmed,
          tip="The moulding's face width"),
    _size("op_trim_d", "Trim projection", 0.005, 0.15, 0.005, 0.03,
          (0.02, 0.03, 0.05), _host_trimmed,
          tip="How far it stands out of the wall's face"),
    Part("op_sill_k", "Stone sill", (("none", "None"), ("stone", "Stone")),
         _host_sill_ok, tip="The stone under its opening, outside"),
    Part("op_sill_side", "Sill side", (("out", "Outside"),
                                       ("in", "Inside")),
         _host_stone, tip=SIDE_TIP),
    _size("op_sill_d", "Sill projection", 0.0, 0.20, 0.01, 0.04,
          (0.03, 0.04, 0.05), _host_stone,
          tip="How far it stands out past the wall's face (or the trim's)"),
    _size("op_sill_t", "Sill thickness", 0.01, 0.12, 0.005, 0.03,
          (0.02, 0.03, 0.05), _host_stone),
    _size("op_sill_x", "Sill past the sides", 0.0, 0.20, 0.01, 0.03,
          (0.0, 0.03, 0.05), _host_stone,
          tip="How far it runs past the opening (or the trim) on each side"))


#: a window WITH LEAVES (2026-10-12, PLANO_JANELAS.md)
def _louvred(o) -> bool:
    return o.get("op") == "sliding" and o.get("louvred") is True


def _casement_n(o) -> int:
    from .structure import window_leaves
    return window_leaves(dict(o, op="casement"))


def _leaf_role(i: int) -> Part:
    """«Leaf i»: fixed, or hinged on its left / right — a casement of 2 or
    more leaves (2026-10-31, PLANO_JANELAS_FOLHAS.md)."""
    def roles(o):
        from .structure import casement_roles
        return casement_roles(dict(o, op="casement"))
    return Part(f"role{i}", f"Leaf {i}",
                (("F", "Fixed"), ("L", "Hinged left"), ("R", "Hinged right")),
                lambda o: o.get("op") == "casement" and _casement_n(o) >= i
                and _casement_n(o) > 1,
                tip="Left to right, seen from inside", dflt=lambda o:
                roles(o)[i - 1])


def _leaf_width(i: int) -> Part:
    """«Leaf i width»: its share of the window, 0 = it shares what the others
    leave (Hugo #83, 04/11/2026: a hinged leaf and a wider fixed one)."""
    return _size(f"lw{i}", f"Leaf {i} width", 0.0, 90.0, 5.0, 0.0,
                 (25.0, 33.0, 50.0, 60.0, 75.0),
                 lambda o: o.get("op") == "casement" and _casement_n(o) >= i
                 and _casement_n(o) > 1, unit="%",
                 tip="Its share of the window's width; 0 = shares the rest")


def _barred(o) -> bool:
    """A glass that can have bars: not a shape, not a shop window, no
    louvres, no awning or pivot (their panes turn)."""
    return o.get("op") in ("fixed", "sliding", "casement", "hung") \
        and o.get("louvred") is not True \
        and o.get("oshape", "rect") == "rect"


#: the leaves' rows go with their count: picking another count lays the
#: usual ones again (ui.library_pick) — and their widths
ROLE_KEYS = tuple(f"role{i}" for i in range(1, 7)) \
    + tuple(f"lw{i}" for i in range(1, 7))


WINDOW_LEAF_PARTS = (
    # a sliding one with LOUVRES (the veneziana — 2026-10-27, his: 3 = 2
    # louvred + 1 glass, 6 = 4 + 2). («louvred», not «shutter»: a shop
    # window's roll-up one)
    Part("louvred", "Louvres", ((False, "None"),
                                (True, "Louvred (veneziana)")),
         _win_op("sliding"),
         tip="Louvred leaves outside, the glass inside — the Brazilian "
             "veneziana"),
    Part("leaves", "Leaves", ((3, "3 (2 louvred + 1 glass)"),
                              (6, "6 (4 louvred + 2 glass)")), _louvred),
    Part("leaves", "Leaves", ((2, "2"), (3, "3"), (4, "4")),
         lambda o: o.get("op") == "sliding" and not _louvred(o)),
    Part("leaves", "Leaves", tuple((k, str(k)) for k in range(1, 7)),
         _win_op("casement")),
    *(_leaf_role(i) for i in range(1, 7)),
    *(_leaf_width(i) for i in range(1, 7)),
    # bars on the glass, a top light (04/11/2026)
    Part("bars_x", "Upright bars", tuple((k, str(k)) for k in range(0, 5)),
         _barred, tip="Glazing bars on each leaf's glass"),
    Part("bars_z", "Cross bars", tuple((k, str(k)) for k in range(0, 5)),
         _barred, tip="Glazing bars on each leaf's glass"),
    _size("top_h", "Top light", 0.0, 1.20, 0.05, 0.0, (0.30, 0.40, 0.50),
          lambda o: _not_shop(o) and o.get("oshape", "rect") == "rect",
          tip="A fixed glass pane over the leaves, a bar between (0: none)"),
    # a pivot window (basculante): its panes, 0 = by its height
    Part("pv_panes", "Panes", ((0, "Auto"), (2, "2"), (3, "3"), (4, "4"),
                               (5, "5"), (6, "6")), _win_op("pivot")),
    Part("handle", "Handle", (("none", "None"), ("lever", "Lever")),
         _win_op("casement")),
    Part("hw_c", "Handle colour", (("silver", "Silver"), ("black", "Black"),
                                   ("bronze", "Bronze")),
         lambda o: o.get("op") == "casement"
         and o.get("handle", "none") != "none"),
    Part("frame_c", "Frame colour", FRAME_COLOURS, _not_shop),
    Part("swing", "Hinge", (("left", "Left"), ("right", "Right")),
         lambda o: o.get("op") == "casement" and _casement_n(o) == 1),
    Part("out", "Opens", ((False, "In"), (True, "Out")),
         _win_op("casement")),
    Part("open", "Open", (), _win_op("sliding", "casement", "awning",
                                     "pivot", "hung"),
         "slider"))
#: a SHOP WINDOW (shopfront.py, 2026-10-11): the shops' sides
SHOP_WINDOW_PARTS = (
    Part("transom", "Bar across", ((True, "Yes, glass over it"),
                                   (False, "No")), _shop),
    Part("shutter", "Roll-up shutter", ((False, "No"), (True, "Yes")),
         _shop),
    Part("sign", "Sign band", ((False, "No"), (True, "Yes")), _shop),
    _size("w", "Width", 0.80, 12.00, 0.05, 3.00, (2.00, 3.00, 4.00, 5.00),
          _shop),
    _size("h", "Height", 1.00, 4.50, 0.05, 2.70, (2.60, 2.70, 3.00), _shop),
    _size("dh", "Bar height", 1.00, 3.00, 0.05, 2.20, (2.10, 2.20, 2.40),
          lambda o: _shop(o) and bool(o.get("transom", True))),
    _size("base", "Base under the glass", 0.0, 0.60, 0.05, 0.0,
          (0.0, 0.20, 0.40), _shop))


def _slab_stack(*layers) -> list:
    """A ready-made slab's layers, top → bottom: (id, name, t, role)."""
    return [{"id": i, "name": n, "t": t, "role": r} for i, n, t, r in layers]


#: the ready-made slabs with LAYERS (slab layers, 2026-10-23)
SLAB_TILES = _slab_stack(("fl", "Porcelain tiles", 0.01, "finish"),
                         ("mb", "Mortar bed", 0.02, "finish"),
                         ("sc", "Screed", 0.04, "finish"),
                         ("co", "Concrete", 0.12, "core"),
                         ("pl", "Plaster", 0.015, "finish"))
SLAB_TIMBER = _slab_stack(("fl", "Timber boards", 0.02, "finish"),
                          ("ul", "Underlay", 0.005, "finish"),
                          ("sc", "Screed", 0.055, "finish"),
                          ("co", "Concrete", 0.12, "core"),
                          ("pl", "Plaster", 0.015, "finish"))
SLAB_ROOF = _slab_stack(("pr", "Protection", 0.03, "finish"),
                        ("wp", "Waterproofing", 0.01, "finish"),
                        ("sc", "Sloped screed", 0.03, "finish"),
                        ("co", "Concrete", 0.12, "core"),
                        ("pl", "Plaster", 0.015, "finish"))


def _door_set(op: str, leaf: str, leaves: int = 1, top_h: float = 0.0) -> dict:
    """What a door's card sets: everything that tells it from the others.
    (A card is a whole model: another one picked leaves nothing of the last.)"""
    return {"op": op, "leaf": leaf, "leaves": leaves, "top_h": top_h,
            "pocket": False, "side": "none",
            **({"top": "square"} if op == "swing" else {})}


def _win_set(op: str, leaves: int | None = None, **more) -> dict:
    """What a window's card sets (see ``_door_set``); roles and widths left
    out are the usual ones."""
    out = {"op": op, "louvred": False, "oshape": "rect", "bars_x": 0,
           "bars_z": 0, "top_h": 0.0}
    if leaves is not None:
        out["leaves"] = leaves
    out.update(more)
    return out


def _shape_set(shape: str) -> dict:
    return _win_set("fixed", oshape=shape)


def _fixed_path(o) -> bool:
    """A profile whose height comes from a rule (Floor, Ceiling…): round a
    room, a face, an element, or an old line drawn in plan. Its own path in
    3D (points clicked, a line) needs none (his call, 06/11)."""
    return o.get("how") not in PF.FREE_HOWS or bool(o.get("pts"))


CATALOG = {
    "door": Shelf("Doors", (
        # «top» square: an arched door is no Swing (the tie, 2026-10-27 —
        # Arched never marked; picking Swing takes the arch off)
        # (a card brings its handle: lever / pull — 2026-10-27)
        Type("swing", "Swing", "door_swing", _door_set("swing", "solid"),
             "Hinged on a jamb, opens to the inside",
             dict(DOOR_INIT, handle="lever")),
        Type("panelled", "Panelled", "door_panelled",
             _door_set("swing", "panels"), "Two raised panels on each face",
             dict(DOOR_INIT, handle="lever")),
        Type("six", "6 panels", "door_six", _door_set("swing", "six"),
             "The classic: six raised panels on each face",
             dict(DOOR_INIT, handle="lever")),
        Type("half", "Half glass", "door_half", _door_set("swing", "half"),
             "Glass over a solid lower half", dict(DOOR_INIT, handle="lever")),
        Type("french", "French", "door_french", _door_set("swing", "glass"),
             "A glazed leaf in a slim frame", dict(DOOR_INIT, handle="lever")),
        Type("plank", "Plank", "door_plank", _door_set("swing", "planks"),
             "Boards on the front; ledges and braces on the back",
             dict(DOOR_INIT, handle="lever")),
        Type("dutch", "Dutch", "door_dutch", _door_set("swing", "dutch"),
             "Two halves, a shelf between them",
             dict(DOOR_INIT, handle="lever")),
        Type("transom", "With top light", "door_transom",
             _door_set("swing", "solid", top_h=0.40),
             "A fixed glass pane over the door",
             {"w": 0.90, "h": 2.50, "handle": "lever"}),
        Type("double", "Double", "door_double",
             _door_set("swing", "solid", 2), "Two leaves meeting in the middle",
             {"w": 1.60, "h": 2.10, "handle": "lever"}),
        Type("double_panelled", "Double panelled", "door_double_panelled",
             _door_set("swing", "panels", 2), "Two panelled leaves",
             {"w": 1.60, "h": 2.10, "handle": "lever"}),
        Type("french2", "French double", "door_french2",
             _door_set("swing", "glass", 2), "Two glazed leaves (porta-balcão)",
             {"w": 1.60, "h": 2.10, "handle": "lever"}),
        Type("barn2", "Double plank", "door_barn2",
             _door_set("swing", "planks", 2), "Two plank leaves: sheds, gates",
             {"w": 2.00, "h": 2.20, "handle": "pull"}),
        # a PATTERN leaf (P3 D5, 30/11/2026 — Pro): a frame round a pattern;
        # Tools ▸ Patterns, a click on the door: another pattern
        *(() if edition.lite() else (
            Type("gate", "Gate (cobogó)", "door_gate",
                 dict(_door_set("swing", "pattern", 2),
                      pattern={"id": "cobogo.square"}),
                 "Two leaves, a cobogó pattern in a frame: a garden's, a "
                 "yard's gate — another pattern: Tools ▸ Patterns, a click "
                 "on it",
                 {"w": 2.40, "h": 2.00, "handle": "pull",
                  "leaf_c": "black"}),
            Type("jali", "Jali door", "door_jali",
                 dict(_door_set("swing", "pattern"),
                      pattern={"id": "kumiko.asanoha"}),
                 "A leaf of lattice in a frame: the air and the light "
                 "through it", dict(DOOR_INIT, handle="lever")),
            Type("screen", "Sliding screen", "door_screen",
                 dict(_door_set("sliding", "pattern"),
                      pattern={"id": "geo.square"}),
                 "A lattice leaf on a rail along the inside face: a "
                 "screen that slides", dict(DOOR_INIT, handle="pull")))),
        # WITH SIDELIGHTS (#31, Drazen — 30/11/2026, Pro): one door, fixed
        # glass beside its leaf; the leaf 0.90 (a pair 1.60), the opening
        # the whole unit
        *(() if edition.lite() else (
            Type("side_right", "Sidelight right", "door_side_right",
                 dict(_door_set("swing", "solid"), side="right",
                      glass="clear"),
                 "A plain leaf, fixed glass on its right",
                 {"w": 1.35, "h": 2.10, "handle": "lever", "side_w": 0.40,
                  "side_n": 1, "side_kick": 0.0}),
            Type("side_left", "Sidelight left (frosted)", "door_side_left",
                 dict(_door_set("swing", "solid"), side="left",
                      glass="opaque"),
                 "A plain leaf, frosted glass on its left: light, no view",
                 {"w": 1.35, "h": 2.10, "handle": "lever", "side_w": 0.40,
                  "side_n": 1, "side_kick": 0.0}),
            Type("side_both", "Both sidelights", "door_side_both",
                 dict(_door_set("swing", "solid"), side="both",
                      glass="clear"),
                 "A plain leaf between two sidelights",
                 {"w": 1.80, "h": 2.10, "handle": "lever", "side_w": 0.40,
                  "side_n": 1, "side_kick": 0.0}),
            Type("side_both_top", "Both + top light", "door_side_both_top",
                 dict(_door_set("swing", "solid", top_h=0.40), side="both",
                      glass="clear", top_n="aligned"),
                 "Two sidelights and a top light over it all, its bars "
                 "over the mullions",
                 {"w": 1.80, "h": 2.50, "handle": "lever", "side_w": 0.40,
                  "side_n": 1, "side_kick": 0.0}),
            Type("side_planks", "Planks + sidelight", "door_side_planks",
                 dict(_door_set("swing", "planks"), side="left",
                      glass="clear", side_n=3),
                 "A leaf of vertical boards, a sidelight of 3 panes on its "
                 "left",
                 {"w": 1.35, "h": 2.10, "handle": "pull", "side_w": 0.40,
                  "side_kick": 0.0}),
            Type("side_panelled", "Panelled + tinted sidelight",
                 "door_side_panelled",
                 dict(_door_set("swing", "panels"), side="right",
                      glass="grey"),
                 "A panelled leaf, grey glass on its right",
                 {"w": 1.35, "h": 2.10, "handle": "lever", "side_w": 0.40,
                  "side_n": 1, "side_kick": 0.0}),
            Type("side_double", "Double + both sidelights",
                 "door_side_double",
                 dict(_door_set("swing", "solid", 2), side="both",
                      glass="clear"),
                 "Two leaves between two sidelights: an entrance",
                 {"w": 2.50, "h": 2.10, "handle": "lever", "side_w": 0.40,
                  "side_n": 1, "side_kick": 0.0}))),
        Type("sliding", "Sliding", "door_sliding",
             _door_set("sliding", "solid"),
             "One leaf on a rail along the inside face",
             dict(DOOR_INIT, handle="pull")),
        Type("sliding2", "Sliding double", "door_sliding2",
             _door_set("sliding", "solid", 2), "Two leaves parting in the middle",
             {"w": 1.60, "h": 2.10, "handle": "pull"}),
        # ONE leaf running into the wall (Scrigno — support #114, 22/11/2026)
        Type("pocket", "Pocket", "door_pocket",
             dict(_door_set("sliding", "solid"), pocket=True),
             "One leaf that runs into the wall (Scrigno type)",
             dict(DOOR_INIT, handle="pull")),
        Type("barn", "Barn", "door_barn", _door_set("sliding", "planks"),
             "A plank leaf on a rail in sight",
             {"w": 1.00, "h": 2.10, "handle": "pull"}),
        Type("glass", "Glass sliding", "door_glass",
             {"op": "sliding", "leaf": "glass", "top_h": 0.0,
              "pocket": False},
             "Glazed leaves in a slim dark frame, in two tracks — the "
             "curtain wall's look", dict(DOOR_INIT, handle="pull")),
        Type("shop", "Shopfront", "door_shop", {"op": "shop", "leaf": "glass"},
             "A shop's whole front: fixed glass panes and a glazed door, a "
             "transom, a base — a roll-up shutter and a sign band if you "
             "like. Selected: «Fill the bay» makes it pier to pier",
             {"w": 4.00, "h": 2.70, "sill": 0.0}),
        Type("garage", "Garage door", "door_garage",
             {"op": "garage", "leaf": "solid", "garage": "sectional"},
             "A sectional garage door: horizontal panels. «Open» lifts it",
             GARAGE_INIT),
        Type("rollup", "Roll-up garage", "door_rollup",
             {"op": "garage", "leaf": "solid", "garage": "rollup"},
             "Slats, with its box and guides inside. «Open» lifts it",
             GARAGE_INIT),
        Type("tilt", "Up-and-over", "door_tilt",
             {"op": "garage", "leaf": "solid", "garage": "tilt"},
             "One panel with ribs, turning up. «Open» lifts it", GARAGE_INIT),
        # (0.15.0, B6: its leaf up to the arch's spring, a half-round glass
        # light over it)
        Type("arched", "Arched", "door_arched",
             {"op": "swing", "top": "arched"},
             "A swing door under a round arch: the leaf up to where the arch "
             "springs, a half-round glass light over it",
             dict(DOOR_INIT, handle="lever"))),
        DOOR_FINISH_PARTS +
        (Part("leaves", "Leaves", ((1, "1"), (2, "2")), _plain_not_glass),
         Part("leaves", "Leaves", ((1, "1"), (2, "2"), (3, "3"), (4, "4"),
                                   (6, "6")), _glass_sliding,
              tip="1: one sliding over a fixed pane · 2: parting in the "
                  "middle · 3, 4, 6: panes in two tracks, the middle ones "
                  "open"),
         Part("swing", "Hinge · slides to", (("left", "Left"),
                                              ("right", "Right")),
              _one_leaf),
         # a swing door opens IN (the wall's inside) or OUT (a customer's
         # review, 2026-10-12: «it can only be inserted inward») — a
         # sliding one of one leaf too: the side its leaf runs on (#113)
         Part("out", "Opens", ((False, "In"), (True, "Out")),
              _opens_sides),
         Part("top", "Top", (("square", "Square"), ("arched", "Arched")),
              lambda o: o.get("op", "swing") == "swing"),
         Part("open", "Open", (), None, "slider"), DOOR_GLASS_PART)
        + SHOP_PARTS + GARAGE_PARTS + DOOR_SIZES + TRIM_PARTS),
    "window": Shelf("Windows", (
        Type("fixed", "Fixed", "win_fixed", _win_set("fixed"),
             "A frame and its glass", WINDOW_INIT),
        Type("fixed_bars", "Fixed with bars", "win_fixed_bars",
             _win_set("fixed", bars_x=1, bars_z=1), "Glazing bars in a cross",
             WINDOW_INIT),
        Type("industrial", "Industrial", "win_industrial",
             _win_set("fixed", bars_x=3, bars_z=3, frame_c="black"),
             "A black frame and small panes",
             {"w": 2.00, "h": 1.60, "sill": 0.90}),
        Type("shop", "Shop window", "win_shop", {"op": "shop"},
             "A shop's display window: fixed panes from the floor, in a "
             "slim dark frame — a bar across with glass over it, a base, a "
             "roll-up shutter and a sign band if you like. As high as the "
             "shopfront, so the lines meet round the corner",
             {"w": 3.00, "h": 2.70, "sill": 0.0}),
        Type("sliding", "Sliding", "win_sliding", _win_set("sliding", 2),
             "Two glazed leaves in two tracks, sliding over each other",
             dict(WINDOW_INIT, w=1.50)),
        Type("sliding3", "Sliding 3", "win_sliding3", _win_set("sliding", 3),
             "Three glazed leaves", dict(WINDOW_INIT, w=2.00)),
        Type("sliding4", "Sliding 4", "win_sliding4", _win_set("sliding", 4),
             "Four glazed leaves: the middle two open", dict(WINDOW_INIT, w=2.40)),
        Type("slide_top", "Sliding + top light", "win_slide_top",
             _win_set("sliding", 3, top_h=0.40),
             "Three sliding leaves under a fixed pane",
             {"w": 2.00, "h": 1.60, "sill": 0.90}),
        Type("louvred3", "Louvred 3", "win_louvred3",
             _win_set("sliding", 3, louvred=True),
             "Veneziana: 2 louvred leaves outside, 1 of glass inside",
             dict(WINDOW_INIT, w=1.50)),
        Type("louvred6", "Louvred 6", "win_louvred6",
             _win_set("sliding", 6, louvred=True),
             "Veneziana: 4 louvred leaves outside, 2 of glass inside",
             dict(WINDOW_INIT, w=2.00)),
        Type("casement", "Casement", "win_casement", _win_set("casement", 2),
             "Two leaves hinged on the jambs, opening in or out", WINDOW_INIT),
        Type("casement1", "Casement 1", "win_casement1",
             _win_set("casement", 1), "One hinged leaf",
             dict(WINDOW_INIT, w=0.70)),
        Type("casement3", "Casement 3", "win_casement3",
             _win_set("casement", 3), "Two hinged leaves, a fixed one between",
             dict(WINDOW_INIT, w=1.80)),
        Type("casement4", "Casement 4", "win_casement4",
             _win_set("casement", 4), "Four hinged leaves, in two pairs",
             dict(WINDOW_INIT, w=2.40)),
        Type("fixed_hinged", "Fixed + hinged", "win_fixed_hinged",
             _win_set("casement", 2, role1="F", role2="L", lw1=65.0),
             "A wide fixed leaf and a narrower hinged one",
             dict(WINDOW_INIT, w=1.80)),
        Type("wide_centre", "Wide fixed centre", "win_wide_centre",
             _win_set("casement", 3, role1="L", role2="F", role3="R",
                      lw2=50.0),
             "A wide fixed pane between two hinged leaves",
             dict(WINDOW_INIT, w=2.40)),
        Type("casement_top", "Casement + top light", "win_casement_top",
             _win_set("casement", 2, top_h=0.40),
             "Two hinged leaves under a fixed pane",
             {"w": 1.20, "h": 1.60, "sill": 0.90}),
        Type("french_bars", "Casement with bars", "win_french_bars",
             _win_set("casement", 2, bars_x=1, bars_z=2),
             "Small panes on each leaf", {"w": 1.20, "h": 1.50, "sill": 0.90}),
        Type("sash", "Sash", "win_sash", _win_set("hung"),
             "Guilhotina: two leaves, the lower one lifts",
             {"w": 0.90, "h": 1.50, "sill": 0.90}),
        Type("sash_bars", "Sash with bars", "win_sash_bars",
             _win_set("hung", bars_x=1, bars_z=1),
             "Guilhotina with small panes",
             {"w": 0.90, "h": 1.50, "sill": 0.90}),
        Type("awning", "Awning", "win_awning", _win_set("awning"),
             "One leaf hinged at its top, its bottom pushed out (maxim-ar) "
             "— bathrooms, kitchens",
             {"w": 0.60, "h": 0.60, "sill": 1.50}),
        # (2026-10-27) the basculante
        Type("pivot", "Pivot", "win_pivot", _win_set("pivot"),
             "Horizontal panes, each turning on its middle (basculante) — "
             "bathrooms, service areas",
             {"w": 0.60, "h": 0.80, "sill": 1.40, "pv_panes": 0}),
        # its shapes, each a card (the arches keep the leaves in their
        # rectangle; the others are fixed glass)
        Type("round_arch", "Round arch", "win_round_arch",
             _shape_set("round_arch"), "A half-round top",
             {"w": 1.00, "h": 1.50, "sill": 0.90}),
        # (F2, 2026-11-13: a customer's balcony opening — its two top
        # corners rounded, the leaves under them)
        Type("round_top", "Rounded top", "win_round_top",
             _shape_set("round_top"), "Its two top corners rounded",
             {"w": 1.20, "h": 1.60, "sill": 0.90, "rise": 0.30}),
        Type("seg_arch", "Segmental arch", "win_seg_arch",
             _shape_set("seg_arch"), "A shallow curved top",
             {"w": 1.20, "h": 1.40, "sill": 0.90}),
        Type("gothic", "Gothic", "win_gothic", _shape_set("pointed"),
             "A pointed arch", {"w": 0.80, "h": 1.80, "sill": 0.90}),
        Type("gable", "Gable top", "win_gable", _shape_set("pentagon"),
             "A top in two slopes", {"w": 1.00, "h": 1.40, "sill": 0.90}),
        Type("bulls_eye", "Bull's eye", "win_bulls_eye", _shape_set("circle"),
             "A round window", {"w": 0.80, "h": 0.80, "sill": 1.20}),
        Type("oval", "Oval", "win_oval", _shape_set("oval"), "An oval window",
             {"w": 0.60, "h": 0.90, "sill": 1.20}),
        Type("triangle", "Triangle", "win_triangle", _shape_set("triangle"),
             "For under a gable", {"w": 1.20, "h": 0.80, "sill": 1.20}),
        Type("trapezoid", "Trapezoid", "win_trapezoid", _shape_set("trapezoid"),
             "Its top narrower, or under a slope",
             {"w": 1.20, "h": 1.00, "sill": 1.00}),
        Type("arch_casement", "Casement under arch", "win_arch_casement",
             _win_set("casement", 2, oshape="round_arch"),
             "Two hinged leaves, a fixed light in the arch",
             {"w": 1.20, "h": 1.90, "sill": 0.80})),
        SHAPE_PARTS + WINDOW_LEAF_PARTS + (GLASS_PART,) + SHOP_WINDOW_PARTS
        + WINDOW_SIZES + TRIM_PARTS + SILL_PARTS),
    # an EMPTY OPENING (László #117, 23/11/2026): it had no library — its
    # shapes only in its own window (Size tab), the panel blank and the
    # manual saying «in the Library». Its shapes now as cards and the Shape
    # row, its sizes, its trim and stone sill — the window's own parts
    "void": Shelf("Openings", tuple(
        Type(f"v_{s}", label, f"void_{s}", {"oshape": s},
             "An opening with nothing in it — a passage, an arch without a "
             "door: the wall is simply cut, from its sill to its head.")
        for s, label in SHAPE_CHOICES),
        SHAPE_PARTS + VOID_SIZES + TRIM_PARTS + SILL_PARTS),
    "wall": Shelf("Walls", (
        # (a ready-made card: none of YOUR types — «wtype» "" — and no
        # layers: one picked on a wall with layers makes it a plain one)
        Type("w15", "15 cm", "wall_15",
             {"t": 0.15, "cw": False, "wtype": "", "layers": None},
             "A 15 cm wall"),
        Type("w20", "20 cm", "wall_20",
             {"t": 0.20, "cw": False, "wtype": "", "layers": None},
             "A 20 cm wall"),
        Type("w10", "Partition", "wall_10",
             {"t": 0.10, "cw": False, "wtype": "", "layers": None},
             "A 10 cm partition"),
        Type("curtain", "Curtain wall", "wall_curtain",
             {"cw": True, "t": 0.15, "wtype": "", "layers": None},
             "Glass from floor to floor: mullions, and a dark band over "
             "each slab's edge — drawn, joined and moved as any wall. Its "
             "window (double-click): the mullions', transoms' and posts' "
             "widths and depths, the glass, the colours")) + tuple(
            # (12/11/2026, his ask: more plain walls, one of timber boards)
            # a thickness + what its faces are made of
            # (materials.WALL_LOOKS: a texture in the Pro, a colour in the
            # Lite) — no layers, none of YOUR types
            Type(k, label, "wall_look_" + look,
                 {"t": t, "cw": False, "wtype": "", "layers": None,
                  "look": look}, tip)
            for k, label, t, look, tip in WALL_CARDS) + (
            # the GRID WALL (gridwall.py, Pro): a frame and its cells
            () if edition.lite() else tuple(
                # (its frame's depth for the next one drawn; one picked
                # for a wall selected keeps the wall's thickness)
                # («look»: None — so it says MORE than «15 cm» / «Partition»,
                # which a grid of that thickness also fits: its card wins)
                Type("gw_" + m, label, "wall_grid_" + m,
                     {"cw": False, "wtype": "", "layers": None,
                      "look": None, "gwm": m}, tip, {"t": GW_T})
                for m, label, tip in GRID_CARDS)) + tuple(
            # BY MARKET (markets.py, 2026-11-02): a click puts the type in
            # the project's types and picks it (frames are the Pro's)
            Type("m_" + m[0], m[1], "mk_" + m[0], {"_market": m[0]}, m[2])
            for m in (() if edition.lite() else MK.TYPES)),
        (Part("cw_band", "Band at each floor", ((True, "Yes"), (False, "No")),
              lambda o: bool(o.get("cw"))),
         # how high it rises over the floor — on the OUTER face, flush with
         # a wall below (his test, 2026-10-14: it was thick and set back)
         _size("cw_band_h", "Band over the floor", 0.0, 1.50, 0.01, 0.10,
               (0.0, 0.10, 0.30, 1.10),
               lambda o: bool(o.get("cw")) and bool(o.get("cw_band", True))),
         Part("cw_rows", "Rows of panes per floor",
              ((0, "1"), (1, "2"), (2, "3"), (3, "4")),
              lambda o: bool(o.get("cw"))),
         _size("cw_s", "Mullions every", 0.50, 3.00, 0.05, 1.25,
               (1.00, 1.25, 1.50, 2.00), lambda o: bool(o.get("cw"))),
         # timber boards: their relief, so a sheet's elevation shows them
         Part("clad", "Boards", (("battens", "Battens"),
                                 # «Smooth», not «Flat»: that word is the
                                 # flat ROOF's (de «Flachdach»), 23/11
                                 ("lap", "Lap siding"), ("none", "Smooth")),
              lambda o: o.get("look") in ("boards_v", "boards_h")
              or o.get("clad") in ("battens", "lap"),
              tip="Battens over the joints, or lap siding — drawn, so a "
                  "sheet's elevation shows the boards"),
         # a grid wall: its columns in each bay (between columns)
         Part("gw_n", "Panes per bay", ((0, "Auto"), (2, "2"), (3, "3"),
                                        (4, "4"), (5, "5"), (6, "6")),
              lambda o: bool(o.get("gwm")),
              tip="How many panes side by side between two columns — "
                  "Auto: as wide as its model makes them"),
         _size("gw_sill", "Panel height", 0.0, 2.00, 0.05, 1.00,
               (0.0, 0.90, 1.00, 1.10, 1.20),
               lambda o: o.get("gwm") in ("industrial", "office", "jali"),
               tip="The opaque panel at the foot, from the floor"),
         _size("gw_band", "Window band", 0.20, 1.50, 0.05, 0.60,
               (0.40, 0.50, 0.60, 0.80),
               lambda o: o.get("gwm") == "industrial",
               tip="The band of awning windows over the panel"),
         Part("gw_corners", "Corners", (("mitred", "Mitred"),
                                        ("butt", "Butt")),
              lambda o: bool(o.get("gwm")),
              tip="How the frame's posts and rails meet: cut at 45°, as a "
                  "PVC or aluminium frame — or the posts running through"),
         # a click on a pane fills it with this (gridcell.py)
         Part("gw_cell", "Fill a pane", (
             ("glass", "Glass"), ("panel", "Panel"), ("awning", "Awning"),
             ("hopper", "Hopper"), ("pivot", "Pivot"),
             ("casement", "Casement"), ("sliding", "Sliding"),
             ("louvre", "Louvre"), ("door", "Door"),
             ("door2", "Double door"), ("door_s", "Sliding door"),
             ("pattern", "Pattern"), ("empty", "Empty")),
              lambda o: bool(o.get("gwm")),
              tip="Pick what goes in, then click the panes of a grid "
                  "wall — only the pane clicked changes (Pattern: the "
                  "wall's, picked in its Cells tab)"),
         Part("gw_join", "Join panes", (("join", "Join"),
                                        ("split", "Split")),
              lambda o: bool(o.get("gwm")),
              tip="Join: click two panes of one bay — they and all "
                  "between them become one (a wide door, a tall glass). "
                  "Split: click a joined pane"),
         # one grid's pattern onto others (phase C)
         Part("gw_pat", "Pattern", (("copy", "Copy"), ("paste", "Paste")),
              lambda o: bool(o.get("gwm")),
              tip="Copy: the selected grid wall's pattern is kept. Paste: "
                  "it goes onto the grid walls selected (their lengths "
                  "and places stay)"),
         # a raised floor's FOUNDATION WALL under it (#32, 01/12/2026 —
         # Pro): shown for an outside wall that has one (or set Off) — the
         # selected walls' own, never the next one's
         *(() if edition.lite() else (
             Part("fd", "Foundation", ((True, "Auto — to the ground"),
                                       (False, "Off")),
                  lambda o: bool(o.get("_fd")),
                  tip="The concrete wall under it, from the floor down to "
                      "the ground (a raised floor) — Off: none under this "
                      "one (a porch's open side, a wall on a beam)"),)))),
    "column": Shelf("Columns", (
        Type("rect", "Rectangular", "col_rect",
             {"section": "rect", "cbase": "none", "ccap": "none"}),
        Type("round", "Round", "col_round",
             {"section": "round", "cbase": "none", "ccap": "none"})) + (
        # neoclassical (column_orders.py, Pro — his ask, 06/11/2026)
        () if edition.lite() else tuple(
            Type(k, label, f"col_{k}",
                 {"section": sec, "cbase": b, "ccap": c}, tip)
            for k, label, sec, b, c, tip in COLUMN_ORDERS)) + (
        # its SECTIONS in sight (sectionlib.py, Pro — 24/11/2026: what the
        # Shape tab makes, on a card, as the beams')
        () if edition.lite() else tuple(
            Type(k, label, f"col_{k}", _column_set(what), tip)
            for k, label, what, tip in COLUMN_SECTIONS)),
        () if edition.lite() else (
            Part("cbase", "Base", (("none", "None"), ("plinth", "Plinth"),
                                   ("tuscan", "Tuscan"), ("doric", "Doric"),
                                   ("attic", "Attic"), ("stepped", "Stepped"),
                                   ("pedestal", "Pedestal")),
                 # (none on a section of its own: column_orders)
                 show=lambda o: o.get("section") != "poly",
                 tip="The column's foot, sized by its width — within its "
                     "height"),
            Part("ccap", "Capital", (("none", "None"), ("slab", "Abacus"),
                                     ("tuscan", "Tuscan"), ("doric", "Doric"),
                                     ("empire", "Empire"),
                                     ("stepped", "Stepped")),
                 show=lambda o: o.get("section") != "poly",
                 tip="The column's head, sized by its width — within its "
                     "height"))),
    "beam": Shelf("Beams", (
        # (a rectangle: «sec» too — a shaped beam is not one of these)
        Type("b1540", "15 × 40", "beam_s", {"w": 0.15, "h": 0.40,
                                            "sec": "rect"}),
        Type("b2045", "20 × 45", "beam_m", {"w": 0.20, "h": 0.45,
                                            "sec": "rect"}),
        Type("b2060", "20 × 60", "beam_l", {"w": 0.20, "h": 0.60,
                                            "sec": "rect"})) + (
        # its SECTIONS in sight (beamshape.py, Pro — his ask, 23/11/2026:
        # what the Shape tab makes, on a card)
        () if edition.lite() else tuple(
            Type(k, label, f"beam_{k}",
                 {"w": w, "h": h, "sec": sec, "tf": tf, "tw": tw}, tip)
            for k, label, sec, w, h, tf, tw, tip in BEAM_SECTIONS))),
    "slab": Shelf("Slabs", (
        # (a plain card: none of YOUR types — «stype» "" — and no layers)
        # (and no joists: «frame» None — a «By market» floor's taken off)
        Type("s12", "12 cm", "slab_12",
             {"t": 0.12, "ceiling": False, "block": False, "stype": "",
              "layers": None, "frame": None}),
        Type("s15", "15 cm", "slab_15",
             {"t": 0.15, "ceiling": False, "block": False, "stype": "",
              "layers": None, "frame": None}),
        Type("s20", "20 cm", "slab_20",
             {"t": 0.20, "ceiling": False, "block": False, "stype": "",
              "layers": None, "frame": None}),
        # slabs with LAYERS (slab layers, 2026-10-23): its top the finished
        # floor, the finishes on top laid room by room
        Type("tiles", "Floor — tiles", "slab_tiles",
             {"t": 0.205, "ceiling": False, "block": False, "stype": "",
              "layers": SLAB_TILES, "frame": None},
             "A floor of tiles: porcelain 1 · mortar bed 2 · screed 4 on a "
             "12 cm slab, plaster 1.5 under it — its top is the finished "
             "floor; the walls stand on the slab"),
        Type("timber", "Floor — timber", "slab_timber",
             {"t": 0.215, "ceiling": False, "block": False, "stype": "",
              "layers": SLAB_TIMBER, "frame": None},
             "A timber floor: boards 2 · underlay 0.5 · screed 5.5 on a 12 cm "
             "slab, plaster 1.5 under it"),
        Type("roofslab", "Roof slab", "slab_roof",
             {"t": 0.225, "ceiling": False, "block": False, "stype": "",
              "layers": SLAB_ROOF, "frame": None},
             "A flat roof's slab: protection 3 · waterproofing 1 · sloped "
             "screed 3 on a 12 cm slab, plaster 1.5 under it"),
        # a CEILING (0.15.0, B4 — Badis' plenum, 2026-10-13): a board hung
        # at its own height over the floor; drawn as a slab («Inside the
        # walls»: a room's in one click), white by default
        Type("ceiling", "Ceiling", "slab_ceiling",
             {"ceiling": True, "block": False, "t": 0.02},
             "A suspended ceiling: a board at its own height over the floor "
             "(the plenum above it) — drawn as a slab, «Inside the walls» "
             "gives a room's in one click"),) + (
        # a PERGOLA's cover (P3 D7, 30/11/2026 — Pro): a ceiling born
        # pierced with slats, over its posts and beams
        () if edition.lite() else (
            Type("pergola", "Pergola cover", "slab_pergola",
                 {"ceiling": True, "block": False, "t": 0.05,
                  "pattern": {"id": "slats.vertical"}},
                 "A pergola's cover: slats at its own height, drawn as a "
                 "slab over the posts and beams — another pattern: Tools ▸ "
                 "Patterns, a click on it"),)) + (
        # BY MARKET (markets.py — PLANO_PISOS_BARROTES 4b): its layers and
        # joists, on the selected slabs and the next ones
        tuple(Type("f_" + m[0], m[1], "fk_" + m[0], MK.floor_set(m[0]), m[2])
              for m in MK.FLOORS)),
        (_size("ch", "Ceiling height", 2.00, 5.00, 0.05, 2.60,
               (2.40, 2.50, 2.60, 2.70, 2.80, 3.00),
               lambda o: bool(o.get("ceiling")),
               tip="Its underside over the level's floor — what is seen "
                   "from the room"),)),
    # the BLOCK (Building elements ▸ Block): a platform, a bench, a mass —
    # drawn as a slab is, but NO slab: never among the slabs' cards (his
    # call, 20/11/2026 — a «Block» card there made his floor slabs blocks,
    # their «Top» then not taken)
    "block": Shelf("Block", (
        Type("block", "Block", "slab_block", {"block": True, "ceiling": False},
             "A BLOCK — a platform, a bench, a mass: drawn as a slab is "
             "(rectangle or point by point), its height and its base over "
             "the floor on the bars below"),),
        (_size("t", "Height", 0.05, 6.00, 0.05, 1.00,
               (0.15, 0.30, 0.45, 0.50, 0.75, 1.00, 1.10, 2.00, 3.00),
               lambda o: bool(o.get("block")),
               tip="How tall the block is (type more: up to 30 m)"),
         _size("base", "Base over the floor", -3.00, 6.00, 0.05, 0.0,
               (0.0,), lambda o: bool(o.get("block")),
               tip="Its bottom over the level's floor (under it: a pit; "
                   "over it: raised)"))),
    "stair": Shelf("Stairs", (
        Type("straight", "Straight", "stair_straight", {"shape": "straight"}),
        Type("L", "L", "stair_l", {"shape": "L"}),
        Type("U", "U", "stair_u", {"shape": "U"})),
        (Part("turn", "Turns", (("right", "Right"), ("left", "Left")),
              _turning),
         # Part B (2026-10-10): a slab under the steps, or open treads on
         # two steel stringers (the modern house's)
         Part("build", "Build", (("concrete", "Concrete"),
                                 ("open", "Open treads"),
                                 ("solid", "Solid"))),
         ANCHOR_PART,
         CUT_PART,
        ) + RAILING_PARTS + (
         _size("w", "Width", 0.60, 3.00, 0.05, 1.20,
               (0.80, 0.90, 1.00, 1.20, 1.50)),
         _size("gap", "Gap between flights", 0.0, 0.60, 0.05, 0.0,
               (0.0, 0.10, 0.20), lambda o: o.get("shape") == "U"),
         _size("landing", "Landing", 0.60, 3.00, 0.05, 1.20,
               (0.90, 1.00, 1.20, 1.50), _turning),
         # typed, it stays (Blondel's no more — the window's «Blondel»
         # button gives it back)
         _size("tread", "Tread", 0.25, 0.32, 0.005, 0.28, (0.28, 0.30),
               also=(("fix_tread", True),)),
         # a platform where it arrives (his idea, 2026-10-18)
         _size("top_landing", "Landing at the top", 0.0, 6.00, 0.05, 0.0,
               (0.0, 1.20, 1.50, 2.00),
               tip="A level platform where it arrives (0: none) — or push "
                   "the grip on its last step's front face"),
         # …and where it starts (his ask, 2026-10-23: stairs in a shaft)
         _size("foot_landing", "Landing at the bottom", 0.0, 6.00, 0.05,
               0.0, (0.0, 1.20, 1.50, 2.00),
               tip="A level platform where it starts (0: none) — the floor "
                   "the stair carries with it, copied with the level; or "
                   "push the grip on its first step"))),
    "ramp": Shelf("Ramps", (
        Type("straight", "Straight", "ramp_straight", {"shape": "straight"}),
        Type("L", "L", "ramp_l", {"shape": "L"}),
        Type("U", "U", "ramp_u", {"shape": "U"})),
        (Part("turn", "Turns", (("right", "Right"), ("left", "Left")),
              _turning),
         # a sloped slab, or a block down to the floor (2026-10-18)
         Part("build", "Build", (("slab", "Slab"), ("solid", "Solid"))),
         ANCHOR_PART,
         CUT_PART) + RAILING_PARTS + (
         _size("w", "Width", 0.80, 8.00, 0.10, 3.00,
               (1.20, 1.50, 3.00, 3.50, 5.50)),
         _size("landing", "Landing", 0.60, 8.00, 0.10, 3.00, (1.50, 3.00),
               _turning),
         _size("slope", "Slope", 1.0, 25.0, 0.5, 20.0,
               (5.0, 8.33, 12.5, 20.0), unit="%",
               also=(("fix", "slope"),)),
         _size("top_landing", "Landing at the top", 0.0, 6.00, 0.05, 0.0,
               (0.0, 1.20, 1.50, 2.00),
               tip="A level platform where it arrives (0: none) — or push "
                   "the grip on its top edge"),
         _size("foot_landing", "Landing at the bottom", 0.0, 6.00, 0.05,
               0.0, (0.0, 1.20, 1.50, 2.00),
               tip="A level platform where it starts (0: none) — or push "
                   "the grip on its bottom edge"))),
    # low walls & guards (guards.py, his go 2026-10-15 — Pro)
    "guard": Shelf("Low walls & guards", (
        Type("wall", "Low wall", "guard_wall", {"kind": "wall"},
             "Masonry, 1.10 m by default — a coping on top if you like",
             {"h": 1.10}),
        Type("wallrail", "Low wall + railing", "guard_wallrail",
             {"kind": "wallrail"},
             "A low wall with a steel or glass railing over it",
             {"h": 1.10}),
        Type("glass", "Glass", "guard_glass", {"kind": "glass"},
             "Glass in a channel on the floor (or on posts), a top rail",
             {"h": 1.10}),
        Type("steel", "Steel", "guard_steel", {"kind": "steel"},
             "Posts and a top rail — balusters, bars or cables "
             "(11 cm clear at most)", {"h": 1.10}),
        # the plot's wall (phase C, 2026-10-17): 2 m, piers, a coping
        Type("boundary", "Boundary wall", "guard_boundary",
             {"kind": "boundary"},
             "A plot's wall — 2.00 m, piers every 3 m, a coping; gates in "
             "its gaps", {"h": 2.00, "cap": True})),
        (Part("how", "How", (("draw", "Draw"), ("edge", "Slab edge"),
                             ("hole", "Round an opening"),
                             ("gap", "Add a gap"), ("gate", "Add a gate")),
              tip="Draw: point by point. Slab edge: click a slab — its free "
                  "edges (no wall) get one. Round an opening: click a "
                  "slab's opening — open where a stair arrives. Add a gap: "
                  "click on one — a passage there. Add a gate: click a gap "
                  "(or a wall: a gap is opened with it)"),
         _size("gap_w", "Gap width", 0.30, 8.00, 0.05, 0.90,
               (0.80, 0.90, 1.20, 3.00), lambda o: o.get("how") in ("gap",
                                                                  "gate")),
         Part("gate_kind", "Gate", (("swing", "Swing"),
                                    ("sliding", "Sliding")),
              lambda o: o.get("how") == "gate",
              tip="Swing: on hinges at the gap's edges, opening into the "
                  "plot. Sliding: on a rail along the inside face"),
         Part("gate_leaves", "Leaves", ((1, "One"), (2, "Two")),
              lambda o: o.get("how") == "gate"),
         Part("gate_style", "Infill", (("bars", "Bars"), ("solid", "Plate"),
                                       ("slats", "Slats")),
              lambda o: o.get("how") == "gate"),
         Part("gate_finish", "Finish", (("anthracite", "Anthracite"),
                                        ("steel", "Steel"),
                                        ("white", "White"),
                                        ("wood", "Wood")),
              lambda o: o.get("how") == "gate",
              tip="Wood slats come in an anthracite frame — two colours"),
         Part("gate_open", "Shown", ((0.0, "Closed"), (0.35, "Ajar"),
                                     (1.0, "Open")),
              lambda o: o.get("how") == "gate"),
         Part("on", "Stands on", (("auto", "Auto"), ("floor", "Floor"),
                                  ("ground", "Ground"), ("roof", "Roof")),
              tip="Auto: on a slab of its level where there is one, else "
                  "the ground. Floor: flat, on its level's floor. Ground: "
                  "on the terrain point by point — its top that high over "
                  "it. Roof: on top of its level's roof — on a pitched one "
                  "its foot follows the slope (a parapet on the "
                  "building)"),
         _size("base", "Bottom above it", -1.0, 6.0, 0.01, 0.0,
               (0.0, 0.10, 0.20),
               tip="Its bottom face this high over what it stands on (the "
                   "slab, the roof, the ground; Floor: the level's zero). "
                   "0 = sitting on it"),
         Part("top", "Top on a slope", (("stepped", "Stepped"),
                                        ("slope", "Follows the slope")),
              lambda o: o.get("kind", "wall") in ("wall", "wallrail", "boundary")
              and o.get("on", "auto") not in ("floor", "roof"),
              tip="Stepped: level steps, each one at most the step's height "
                  "(masonry). Follows the slope: its top that high over the "
                  "ground the whole way"),
         Part("cap", "Top", ((False, "Plain"), (True, "Coping")),
              lambda o: o.get("kind", "wall") in ("wall", "boundary")),
         Part("rail_top", "Railing", (("steel", "Steel"), ("glass", "Glass")),
              lambda o: o.get("kind") == "wallrail"),
         Part("rail_infill", "Infill", (("vertical", "Balusters"),
                                        ("bars", "Bars"),
                                        ("cables", "Cables")),
              lambda o: o.get("kind") == "steel" or (
                  o.get("kind") == "wallrail"
                  and o.get("rail_top", "steel") == "steel")),
         _size("rail_clear", "Gap between bars", 0.05, 0.30, 0.01, 0.11,
               (0.11, 0.15, 0.20, 0.25),
               lambda o: o.get("kind") == "steel" or (
                   o.get("kind") == "wallrail"
                   and o.get("rail_top", "steel") == "steel"),
               tip="The clear gap between balusters (or bars, cables) — "
                   "11 cm is the most NBR 14718 allows where people can "
                   "fall; wider: fewer bars, a lighter model"),
         Part("rail_fix", "Glass fixing", (("frameless", "Frameless"),
                                           ("posts", "On posts")),
              lambda o: o.get("kind") == "glass"),
         Part("insert", "The line drawn is its", (("centre", "Centre"),
                                                  ("left", "Left face"),
                                                  ("right", "Right face")),
              lambda o: o.get("how", "draw") == "draw",
              tip="Draw along a slab's edge or a wall's face: the line is "
                  "that face (Tab while drawing: the other one)"),
         _size("h", "Height", 0.30, 3.00, 0.05, 1.10,
               (0.90, 1.00, 1.10, 1.20, 1.80, 2.00)),
         _size("t", "Thickness", 0.05, 0.60, 0.01, 0.15,
               (0.10, 0.15, 0.20),
               lambda o: o.get("kind", "wall") in ("wall", "wallrail", "boundary")),
         _size("pier_s", "Piers every", 0.0, 10.0, 0.05, 3.00,
               (0.0, 2.50, 3.00, 4.00), lambda o: o.get("kind") == "boundary",
               tip="Piers at its ends, bends, steps and gaps, and at most "
                   "this far apart — 0 = none"),
         _size("wall_h", "Low wall under it", 0.10, 1.50, 0.05, 0.40,
               (0.30, 0.40, 0.60), lambda o: o.get("kind") == "wallrail"),
         _size("step_h", "Each step at most", 0.05, 0.50, 0.01, 0.15,
               (0.10, 0.15, 0.20, 0.30),
               lambda o: o.get("kind", "wall") in ("wall", "wallrail", "boundary")
               and o.get("on", "auto") not in ("floor", "roof")
               and o.get("top", "stepped") == "stepped"))),
    # «Surroundings» (streets.py, his OK 2026-10-25 — Pro): all that is
    # outside the building; a street first
    "street": Shelf("Surroundings", (
        Type("street", "Street", "street", {},
             "Asphalt, curbs and sidewalks — along a side of the plot in "
             "one click, or by its axis; where two meet, the corner turns "
             "round"),),
        (_SURR_GO("street"),
         Part("how", "How", (("plot", "Along the plot"),
                             ("axis", "By axis")),
              tip="Along the plot: click a side of the plot — the street "
                  "runs along it, outside; the next side clicked turns the "
                  "corner. By axis: its axis point by point, as walls"),
         Part("align", "Line drawn", (("centre", "Axis"),
                                      ("out", "Street outside"),
                                      ("in", "Street inside")),
              lambda o: (o.get("how") == "axis") if "how" in o
              else not o.get("edges"),
              tip="By axis: the line you click is the street's axis — or "
                  "its sidewalk's back edge, the whole street outside it "
                  "(round a block: outside the ring) or inside it"),
         Part("sides", "Sidewalks", (("both", "Both"), ("plot", "Plot side"),
                                    ("none", "None"))),
         Part("line", "Centre line", ((False, "None"), (True, "Yellow"))),
         _size("w", "Road width", 2.0, 40.0, 0.10, 7.00,
               (5.00, 6.00, 7.00, 9.00, 12.00)),
         _size("walk", "Sidewalk", 0.50, 10.0, 0.05, 2.00,
               (1.50, 2.00, 2.50, 3.00),
               lambda o: o.get("sides", "both") != "none"),
         _size("curb", "Curb height", 0.0, 0.40, 0.01, 0.15,
               (0.10, 0.15, 0.20),
               lambda o: o.get("sides", "both") != "none",
               tip="The sidewalk's top over the road (0: level with it)"),
         _size("r", "Corner radius", 0.0, 20.0, 0.50, 5.00,
               (3.00, 5.00, 8.00),
               tip="Where two streets meet: the curb turns the corner "
                   "round this radius"))),
    # Surroundings ▸ PAVING (paving.py — Pro, PLANO_PAVIMENTOS.md, his OK
    # 26/11/2026): a card = what the ground is made of there; HOW it is
    # drawn (a shape, a path, round the house), its width, its height
    "paving": Shelf("Surroundings", tuple(
        # (its height follows the card in ui._paving_pick: a deck 15 cm
        # up, flush again after it — a height typed by hand stays)
        Type(c["key"], c["label"], "pave_" + c["key"], {"card": c["key"]},
             c["tip"])
        for c in _PV.CARDS),
        (_SURR_GO("paving"),
         Part("how", "How", tuple((v, t) for v, t, _i in _PVH),
              kind="icons", icons=tuple(i for _v, _t, i in _PVH),
              tip="A shape: a rectangle (from a corner, its centre, rotated), "
                  "point by point, a circle. Path: its axis point by point, "
                  "as walls (C closes it into a ring). Around the house: one "
                  "click on the house — a sidewalk all round its walls"),
         _size("w", "Width", 0.20, 20.0, 0.05, 1.20,
               (0.60, 0.90, 1.20, 1.50, 2.00),
               lambda o: o.get("how") == "path",
               tip="The path's width — its axis in the middle"),
         _size("wa", "Width", 0.20, 20.0, 0.05, 1.00,
               (0.60, 0.80, 1.00, 1.20, 1.50),
               lambda o: o.get("how") == "around",
               tip="How far the sidewalk reaches out from the walls"),
         _size("h", "Height", -0.50, 1.00, 0.01, 0.0,
               (-0.10, 0.0, 0.05, 0.15),
               tip="Over the ground (+: a deck, a raised walk) or under it "
                   "(−: a bed) — 0: flush with the ground"))),
    # Tools ▸ Along a path ▸ PROFILES (along.py — Pro, PLANO_TOOLS_CAMINHO.md
    # 2026-10-29): a card = a profile, and where it comes to sit
    "profile": Shelf("Profiles", tuple(
        Type(k, PF.label(k), f"profile_{k}", {"profile": k},
             PF.NATIVE[k][5],
             {"anchor": PF.anchor_of(k)[0]} | (
                 {"z": PF.anchor_of(k)[1]} if PF.anchor_of(k)[0] == "height"
                 else {}))
        for k in PF.NATIVE),
        (Part("how", "How", PF.HOWS,
              tip="Point by point: click where it runs, at any height, in 3D "
                  "(Tab: the other side). On a line: click a line and the "
                  "profile runs along it, level, sloped or curved. Closed "
                  "loop: click a line or a face and it runs all round, in "
                  "one click. Circle: "
                  "click the centre on a face, then the radius (a medallion). "
                  "Rectangle: click two opposite corners on a face (a raised "
                  "panel). By room: "
                  "click inside a room — round its walls, stopping at the "
                  "doors, and it follows them when they move. By wall face: "
                  "click a wall's face — all of it (Shift + click: the next "
                  "face joins). By element: click a column or a beam — round "
                  "it (Floor: its base, Ceiling: its top)"),
         # (his screen, 07/11: «Width / Height» read swapped on an upright
         # strip — names that hold whichever way the profile runs)
         _size("pw", "Depth", 0.005, 2.0, 0.005, 0.10,
               (0.02, 0.05, 0.10, 0.20, 0.40),
               tip="How far it stands out"),
         _size("ph", "Face size", 0.005, 2.0, 0.005, 0.10,
               (0.05, 0.10, 0.20, 0.40, 0.80),
               tip="The size of its visible face, across the line it runs on"),
         Part("halign", "Align", PF.HALIGNS, lambda o: not _fixed_path(o),
              tip="Where its line runs on it. Outside: its back on the line, "
                  "all of it out. Centre: the line through its middle. "
                  "Inside: its front on the line, all of it in"),
         Part("valign", "Vertical align", PF.VALIGNS,
              lambda o: not _fixed_path(o),
              tip="Top: its top on the line, hanging under it. Middle: the "
                  "line through its middle. Bottom: its foot on the line"),
         Part("anchor", "On", PF.ANCHORS, _fixed_path,
              tip="Floor: a baseboard. Ceiling: a crown, its top under the "
                  "slab above. Height: its foot this high over the floor. "
                  "Wall top: its top at the top of the wall it runs along "
                  "(a cornice)"),
         _size("z", "Foot height", -2.0, 6.0, 0.05, 0.90,
               (0.0, 0.90, 1.00, 2.80),
               lambda o: _fixed_path(o) and o.get("anchor") == "height",
               tip="Its foot over the level's floor — below the floor "
                   "(a plinth down to the garden): negative"),
         Part("cut", "Doors & windows", ((True, "Stops at them"),
                                        (False, "Runs on")),
              tip="Where a door or a window crosses it, it stops (round the "
                  "trim) — or runs on over it"),
         Part("run", "Run", PF.RUNS,
              tip="Continuous: one piece. Repeat: pieces this long with a "
                  "gap between them, spread evenly (a broken frieze, deck "
                  "boards)"),
         _size("piece", "Piece", 0.05, 10.0, 0.05, 0.60,
               (0.20, 0.30, 0.60, 1.00), lambda o: o.get("run") == "repeat"),
         _size("gap", "Gap", 0.0, 5.0, 0.01, 0.30,
               (0.05, 0.10, 0.30, 0.50), lambda o: o.get("run") == "repeat"))),
    # Tools ▸ Along a path ▸ COPIES (copies.py — Pro, part 4): a card = the
    # object copied; «From the model» takes one that is in the model
    "copy": Shelf("Copies", tuple(
        Type(k, PF.COPY_OBJECTS[k][0], f"copy_{k}", {"obj": k},
             PF.COPY_OBJECTS[k][1])
        for k in PF.COPY_OBJECTS) + (
        Type(PF.COPY_MINE, "From the model", "copy_mine",
             {"obj": PF.COPY_MINE},
             "This card, then click the object in the model (or select it "
             "first), then its path. Columns and footings become real ones, "
             "each editable; anything else, copies of its faces"),),
        (Part("how", "How", PF.COPY_HOWS,
              tip="Point by point: along a line you draw, at any height. On "
                  "a line: click one that is in the model. Closed loop: click "
                  "a line or a face and they stand all round it, in one "
                  "click. Circle: click the centre on a face, then the "
                  "radius. Rectangle: click two opposite corners on a face. "
                  "By room: click "
                  "inside a room — the copies run round its walls. By wall "
                  "face: along a wall's face (Shift + click: the next face "
                  "joins)"),
         Part("mode", "Where", PF.COPY_MODES,
              tip="Whole path: spread over all of it. Each segment: each "
                  "side on its own, a copy at every corner. Corners only: "
                  "one at each corner"),
         Part("by", "Spread by", PF.COPY_BY,
              lambda o: o.get("mode", "path") != "corners",
              tip="Count: this many. Spacing: at most this far apart, "
                  "evenly. Gap: this clear space between them (a fence)"),
         Part("count", "Count", tuple((n, str(n)) for n in
                                      (2, 3, 4, 5, 6, 8, 10, 12, 16, 20)),
              lambda o: o.get("mode", "path") != "corners"
              and o.get("by", "spacing") == "count"),
         _size("spacing", "Spacing", 0.20, 50.0, 0.05, 2.00,
               (1.00, 1.50, 2.00, 3.00, 5.00),
               lambda o: o.get("mode", "path") != "corners"
               and o.get("by", "spacing") == "spacing"),
         _size("gap", "Gap", 0.0, 10.0, 0.01, 0.10,
               (0.05, 0.10, 0.15, 0.20),
               lambda o: o.get("mode", "path") != "corners"
               and o.get("by", "spacing") == "gap"),
         Part("ends", "Ends", ((True, "A copy at each"), (False, "Inside")),
              lambda o: o.get("mode", "path") != "corners"
              and o.get("by", "spacing") == "count"),
         Part("turn", "Turns", PF.COPY_TURN),
         Part("rot", "Rotation", ((0.0, "0°"), (90.0, "90°"),
                                  (180.0, "180°"), (270.0, "270°"))),
         _size("off", "Off the line", -5.0, 5.0, 0.05, 0.0,
               (0.0, 0.30, 0.50, 1.00),
               tip="How far from the line (or the walls) — the side: Tab "
                   "while drawing"),
         _size("base", "Raised", -2.0, 10.0, 0.05, 0.0, (0.0,),
               tip="Its foot over the level's floor"),
         Part("cut", "Doors", ((True, "Skips them"), (False, "Runs on")),
              lambda o: o.get("how") in ("room", "face"),
              tip="No copy in front of a door"))),
    # INTERIOR (16/12/2026 — PLANO_INTERIORES.md, Pro): one card per TOOL
    # (no model here: the strip never mixes two tools' — his worry); the
    # card opens its library's window
    "interior": Shelf("Interior", (
        Type("drapery", "Curtains & blinds", "drape_tool",
             {"tool": "drapery"},
             "Curtains and blinds on the windows and doors — pick one, then "
             "click the window"),
        # (PLANO_FORROS.md F1, 20/12/2026)
        Type("fceiling", "Ceilings", "ceil_tool", {"tool": "fceiling"},
             "Designed ceilings — steps, coves, wood, figures: pick one, "
             "then click inside a room")), ()),
    # FEATURE CEILINGS (ceilings.py): a card sets its model; a click in a
    # room fills it, wall to wall — it follows the walls
    "fceiling": Shelf("Ceilings", tuple(
        Type(k, lbl, "ceil_" + k, {"kind": k}, tip)
        for _g, k, lbl, tip, _s in CE.PRESETS), ()),
    # CURTAINS & BLINDS (interior.py): a card sets its model; the rest is
    # by itself (interior.place)
    "drapery": Shelf("Curtains & blinds", (
        *_drape_types(),
        *_blind_types()),
        (Part("span", "Goes on", (("window", "One window"),
                                  ("wall", "Whole wall"),
                                  ("corner", "Around the corner"),
                                  ("room", "Every window in the room")),
              _drape_wall,
              tip="Whole wall: from one side wall to the other — a curved "
                  "wall too"),
         Part("span", "Goes on", (("window", "One window"),
                                  ("room", "Every window in the room")),
              lambda o: not _drape_wall(o)),
         Part("opened", "Open", (), lambda o: o.get("kind") != "tied",
              kind="slider"),
         Part("sopen", "Sheer open", (), _drape_double, kind="slider"),
         Part("cover", "Covers", (), lambda o: o.get("kind") == "cafe",
              kind="slider", tip="How much of the window, from its sill"),
         Part("tilt", "View through", (),
              _drape_is("venetian", "alu", "vertical", "shutters", "dual"),
              kind="slider", tip="Its slats (its bands): shut — wide open"),
         Part("slatc", "Finish", SLAT_COLORS,
              lambda o: o.get("kind") in ("venetian", "alu", "shutters")
              or o.get("kind") == "panel" and o.get("strips") == "yes",
              kind="swatch"),
         Part("color", "Fabric", DRAPE_COLORS,
              lambda o: o.get("kind") not in ("venetian", "alu",
                                              "shutters"), kind="swatch"),
         Part("scolor", "Sheer fabric", DRAPE_COLORS, _drape_double,
              kind="swatch"),
         Part("cloth", "Fabric lets light through",
              (("opaque", "No"), ("sheer", "Yes")),
              lambda o: o.get("kind") not in (
                  "double", "sheer", "blackout", "dual", "venetian", "alu",
                  "shutters")),
         _size("slat", "Slat width", 0.015, 0.20, 0.001, 0.05,
               (0.025, 0.05, 0.063, 0.089, 0.127),
               _drape_is("venetian", "alu", "vertical", "shutters"),
               window=True),
         Part("ladder", "Slats hang on", (("cord", "Cords"), ("tape", "Tapes")),
              _drape_is("venetian"),
              window=True),
         Part("strips", "Wooden strips", (("no", "No"), ("yes", "Yes")),
              _drape_is("panel")),
         _size("wide", "Panel width", 0.30, 1.50, 0.05, 0.70,
               (0.50, 0.60, 0.70, 0.90), _drape_is("panel"),
               window=True),
         Part("units", "Side by side", (("auto", "Auto"), ("1", "1"),
                                        ("2", "2"), ("3", "3"),
                                        ("4", "4")),
              _drape_is("roller", "dual", "roman", "venetian", "alu",
                        "honeycomb"),
              tip="Each one opened on its own: pull its arrow"),
         Part("head", "Heading", (("auto", "Auto"),) + DRAPE_HEADS,
              lambda o: o.get("kind") in ("sheer", "blackout", "double",
                                          "boxed", "tied", "cafe"),
              window=True),
         Part("sheer", "Sheer one", (("front", "To the room"),
                                     ("behind", "By the window")),
              _drape_double, window=True),
         Part("full", "Folds", ((1.5, "Few"), (2.0, "Normal"),
                                (2.5, "Many")), _drape_cloth),
         Part("leaves", "Leaves", (("auto", "Auto"), ("one", "One"),
                                   ("two", "Two")),
              lambda o: not _drape_blind(o),
              tip="Auto: one up to 1.20 m, two over it", window=True),
         Part("stack", "Gathered", (("left", "Left"), ("right", "Right")),
              lambda o: not _drape_blind(o) and o.get("leaves") == "one",
              window=True),
         Part("rail", "Hung on", (("track", "A track"), ("rod", "A rod")),
              _drape_rail),
         Part("track", "Metal", (("white", "White"), ("black", "Black"),
                                 ("silver", "Silver"), ("brass", "Brass"),
                                 ("bronze", "Bronze"), ("wood", "Wood")),
              lambda o: o.get("kind") not in ("roman", "venetian", "alu",
                                              "shutters")),
         Part("finial", "Rod's ends", (("ball", "Ball"), ("cap", "Cap"),
                                       ("point", "Point"),
                                       ("none", "Plain")),
              lambda o: _drape_rod(o) and _drape_box(o) == "none",
              window=True),
         Part("pelmet", "Pelmet", (("none", "None"), ("box", "Box"),
                                   ("valance", "Valance")),
              lambda o: _drape_wall(o) and o.get("kind") != "boxed"),
         Part("cassette", "Box over it", (("none", "No"), ("box", "Yes")),
              lambda o: _drape_blind(o) and o.get("kind") != "shutters"),
         Part("boxc", "Box colour", (("white", "White"),
                                     ("fabric", "Its own"),
                                     ("wood", "Wood"), ("black", "Black")),
              lambda o: _drape_box(o) == "box"),
         _size("boxh", "Pelmet height", 0.05, 0.60, 0.01, 0.18,
               (0.15, 0.20, 0.25, 0.30),
               lambda o: _drape_box(o) != "none",
               window=True),
         Part("top", "Hung from", (("ceiling", "The ceiling"),
                                   ("above", "Above the window"),
                                   ("height", "A height")),
              _drape_wall,
              tip="The ceiling: right under a cornice, if there is one"),
         _size("above", "Over the window", 0.0, 0.60, 0.01, 0.12,
               (0.10, 0.15, 0.20),
               lambda o: _drape_wall(o) and o.get("top") == "above",
               window=True),
         _size("zt", "Height from the floor", 1.0, 5.0, 0.01, 2.50,
               (2.20, 2.40, 2.50, 2.60, 2.70),
               lambda o: _drape_wall(o) and o.get("top") == "height",
               window=True),
         _size("off", "Off the wall", 0.07, 0.50, 0.01, 0.10,
               (0.10, 0.15, 0.20), lambda o: not _drape_blind(o),
               window=True),
         Part("bottom", "Down to", (("floor", "The floor"),
                                    ("sill", "Under the sill")),
              lambda o: _drape_wall(o) and not o.get("_door")),
         _size("gap", "Off the floor", 0.0, 0.30, 0.01, 0.01,
               (0.01, 0.05, 0.10),
               lambda o: _drape_wall(o)
               and (o.get("_door") or o.get("bottom") != "sill"),
               window=True),
         _size("tieh", "Tie height", 0.40, 2.0, 0.05, 0.95,
               (0.80, 0.95, 1.10), lambda o: o.get("kind") == "tied"),
         _size("ext", "Past the window, each side", 0.0, 1.0, 0.05, 0.20,
               (0.10, 0.20, 0.30, 0.50),
               lambda o: not _drape_blind(o) and not _drape_along(o),
               window=True),
         _size("endl", "Free at its left end", 0.0, 3.0, 0.05, 0.0,
               (0.50, 1.0, 1.50, 2.0), _drape_along, window=True),
         _size("endr", "Free at its right end", 0.0, 3.0, 0.05, 0.0,
               (0.50, 1.0, 1.50, 2.0), _drape_along, window=True),
         Part("mount", "Hung", (("auto", "Auto"), ("in", "In the reveal"),
                                ("out", "On the wall face")),
              _drape_blind))),
    # GRIDS (glazing.py — Pro): glass grids (his go 2026-10-15) and, since
    # 2026-10-27 (PLANO_GRADES.md), the open ones — a cobogó, a lattice,
    # slats. A card sets its kind's sizes (glazing.KIND_SET, copied here:
    # the library needs no Qt model of its own)
    "glazing": Shelf("Grids", (
        Type("industrial", "Industrial", "glaz_industrial",
             {"kind": "industrial"},
             "Thin black steel, small square panes (about 50 × 50)",
             {"by": "size", "pw": 0.50, "ph": 0.50, "fw": 0.03, "fd": 0.05,
              "mw": 0.025, "md": 0.04, "frame": "black", "fr_on": True}),
        Type("aluminium", "Aluminium", "glaz_aluminium",
             {"kind": "aluminium"},
             "A wider silver frame, big panes (about 1.00 × 1.00)",
             {"by": "size", "pw": 1.00, "ph": 1.00, "fw": 0.05, "fd": 0.07,
              "mw": 0.04, "md": 0.06, "frame": "silver", "fr_on": True}),
        Type("partition", "Partition", "glaz_partition",
             {"kind": "partition"},
             "A glass partition: vertical muntins only",
             {"by": "size", "pw": 0.90, "fw": 0.04, "fd": 0.06, "mw": 0.03,
              "md": 0.05, "frame": "dark", "fr_on": True}),
        Type("arched", "Arched top", "glaz_arched", None, "Coming"),
        Type("round", "Round", "glaz_round", None, "Coming"),
        Type("square", "Square", "grid_square", {"kind": "square"},
             "An open square grid, no glass — black iron bars (about 15 × "
             "15)",
             {"by": "size", "pw": 0.15, "ph": 0.15, "fw": 0.03, "fd": 0.03,
              "mw": 0.02, "md": 0.02, "frame": "black", "fr_on": True}),
        Type("diamond", "Diamond", "grid_diamond", {"kind": "diamond"},
             "An open diamond grid, no glass — black iron bars (cells about "
             "30 × 15)",
             {"by": "size", "pw": 0.30, "ph": 0.15, "fw": 0.03, "fd": 0.03,
              "mw": 0.02, "md": 0.02, "frame": "black", "fr_on": True}),
        Type("lattice", "Lattice", "grid_lattice", {"kind": "lattice"},
             "A timber lattice: flat laths crossed at 45° (about 12 × 12)",
             {"by": "size", "pw": 0.12, "ph": 0.12, "fw": 0.04, "fd": 0.03,
              "mw": 0.04, "md": 0.015, "frame": "wood", "fr_on": True}),
        Type("vslats", "Vertical slats", "grid_vslats", {"kind": "vslats"},
             "Timber slats side by side (4 × 4 cm, 3 cm apart), no frame",
             {"by": "size", "pw": 0.07, "fw": 0.04, "fd": 0.04, "mw": 0.04,
              "md": 0.04, "frame": "wood", "fr_on": False}),
        Type("hslats", "Horizontal slats", "grid_hslats", {"kind": "hslats"},
             "Aluminium louvres one over the other (10 cm, 18 cm apart)",
             {"by": "size", "ph": 0.18, "fw": 0.03, "fd": 0.03, "mw": 0.10,
              "md": 0.02, "frame": "silver", "fr_on": True}),
        # D7 (2026-10-27): on a WINDOW, outside — it follows the window
        Type("bars", "Security bars", "grid_bars", {"kind": "bars"},
             "Security bars on a window, outside: 16 mm bars 12 cm apart "
             "through 2 flat bars — click the window",
             {"by": "size", "pw": 0.12, "fw": 0.03, "fd": 0.02, "mw": 0.016,
              "md": 0.016, "rows": 2, "frame": "black", "fr_on": True})),
        (Part("place", "Where", (("void", "In an Opening"),
                                 ("free", "Free (2 points)")),
              lambda o: o.get("kind") != "bars",
              tip="In an Opening: click a wall's Opening (a void) — it "
                  "fills it, and follows it. Free: two points, a "
                  "partition anywhere"),
         Part("by", "Panes by", (("size", "Their size"),
                                 ("count", "Columns × rows")),
              lambda o: not _grid_open_kind(o)),
         Part("frame", "Frame", (("black", "Black"), ("dark", "Dark"),
                                 ("silver", "Silver"), ("white", "White"),
                                 ("bronze", "Bronze")),
              lambda o: not _grid_open_kind(o)),
         Part("frame", "Colour", (("black", "Black"), ("dark", "Dark"),
                                  ("silver", "Silver"), ("white", "White"),
                                  ("bronze", "Bronze"), ("wood", "Wood")),
              _grid_open_kind),
         Part("fr_on", "Frame", ((True, "Yes"), (False, "No")),
              _grid_open_kind),
         Part("bead", "Glazing bead", ((True, "Both faces"), (False, "None")),
              lambda o: not _grid_open_kind(o)),
         Part("opaque", "Glass", ((False, "See-through"), (True, "Opaque")),
              lambda o: not _grid_open_kind(o)),
         _size("pw", "Pane width", 0.10, 3.00, 0.05, 0.50, (0.30, 0.50, 1.00),
               lambda o: o.get("by", "size") == "size"
               and not _grid_open_kind(o)),
         _size("ph", "Pane height", 0.10, 3.00, 0.05, 0.50, (0.30, 0.50, 1.00),
               lambda o: o.get("by", "size") == "size"
               and o.get("kind") != "partition" and not _grid_open_kind(o)),
         # the open ones: their cell (slats: from one to the next)
         _size("pw", "Cell width", 0.03, 1.50, 0.01, 0.15,
               (0.07, 0.12, 0.15, 0.30),
               lambda o: _grid_open_kind(o) in ("square", "diamond",
                                                "lattice")),
         _size("ph", "Cell height", 0.03, 1.50, 0.01, 0.15,
               (0.12, 0.15, 0.30),
               lambda o: _grid_open_kind(o) in ("square", "diamond",
                                                "lattice")),
         _size("pw", "Slat spacing", 0.03, 1.00, 0.005, 0.07,
               (0.06, 0.07, 0.10),
               lambda o: _grid_open_kind(o) == "vslats",
               tip="From one slat to the next (the slat and its gap)"),
         _size("ph", "Slat spacing", 0.03, 1.00, 0.005, 0.18,
               (0.12, 0.18, 0.25),
               lambda o: _grid_open_kind(o) == "hslats",
               tip="From one louvre to the next (the louvre and its gap)"),
         _size("pw", "Bar spacing", 0.06, 0.30, 0.005, 0.12,
               (0.10, 0.12, 0.15),
               lambda o: _grid_open_kind(o) == "bars",
               tip="From one bar to the next"),
         _size("rows", "Flat bars", 0, 6, 1, 2, (1, 2, 3),
               lambda o: _grid_open_kind(o) == "bars", unit="",
               tip="The flat bars across, evenly spaced"),
         _size("mw", "Bar width", 0.005, 0.20, 0.005, 0.02,
               (0.02, 0.04, 0.10), _grid_open_kind,
               tip="The bar as seen from the front"),
         _size("md", "Bar depth", 0.005, 0.20, 0.005, 0.02,
               (0.015, 0.02, 0.04), _grid_open_kind,
               tip="The bar through the wall"),
         _size("cols", "Columns", 1, 20, 1, 4, (2, 3, 4, 6),
               lambda o: o.get("by") == "count" and not _grid_open_kind(o),
               unit=""),
         _size("rows", "Rows", 1, 20, 1, 4, (2, 3, 4, 6),
               lambda o: o.get("by") == "count"
               and o.get("kind") != "partition" and not _grid_open_kind(o),
               unit=""),
         # his first ask: push the glass in / out inside the frame
         _size("gpos", "Glass from the outer face", 0.0, 0.10, 0.001, 0.025,
               (0.01, 0.025), lambda o: not _grid_open_kind(o)),
         _size("fw", "Frame width", 0.01, 0.15, 0.005, 0.03,
               (0.03, 0.05, 0.08), lambda o: o.get("fr_on", True) is not False
               or not _grid_open_kind(o)),
         _size("fd", "Frame depth", 0.01, 0.20, 0.005, 0.05,
               (0.05, 0.07, 0.10), lambda o: o.get("fr_on", True) is not False
               or not _grid_open_kind(o)),
         # in an Opening: ITS sizes — the opening changes, the grid follows
         # (his test, 2026-10-15: they must go together)
         # (on a window: the WINDOW's — the bars follow it)
         _size("op_w", "Width", 0.30, 6.00, 0.05, 1.20, (0.80, 1.20, 1.60),
               lambda o: o.get("place", "void") != "free"),
         _size("op_h", "Height", 0.30, 4.00, 0.05, 2.00, (1.20, 2.00, 2.10),
               lambda o: o.get("place", "void") != "free"),
         _size("op_sill", "Sill", 0.0, 3.00, 0.05, 0.0, (0.0, 0.90, 1.10),
               lambda o: o.get("place", "void") != "free"),
         _size("h", "Height", 0.20, 6.00, 0.05, 2.10, (1.00, 2.10, 2.60),
               lambda o: o.get("place") == "free"),
         # 2026-11-16: below the floor too (a lattice down to the garden
         # under a raised porch) — its own window already took −1.0
         _size("base", "Sill", -1.0, 3.00, 0.05, 0.0, (0.0, 0.90, 1.10),
               lambda o: o.get("place") == "free",
               tip="Its foot over the level's floor — below the floor: "
                   "negative"),
         # (his ask, 16/11 — as a wall's: where the line drawn runs)
         Part("galign", "Line drawn", (("centre", "Centre"),
                                       ("outside", "Outer face"),
                                       ("inside", "Inner face")),
              lambda o: o.get("place") == "free",
              tip="Where the line you draw runs through the grid: its "
                  "middle, its outer face or its inner face"),
         Part("outside", "Outside face", (("right", "Right"),
                                          ("left", "Left")),
              lambda o: o.get("place") == "free",
              tip="Which side of the line is outside, looking from where "
                  "you start to where you end")) + GRID_TRIM_PARTS),
    "roof": Shelf("Roofs", (
        Type("gable", "Gable", "roof_gable", {"kind": "gable"},
             "Two slopes, a triangle of wall at each end"),
        Type("hip", "Hip", "roof_hip", {"kind": "hip"},
             "Four slopes, eaves all round"),
        Type("flat", "Flat", "roof_flat", {"kind": "flat"},
             "A slab, with a parapet if you like"),
        Type("shed", "Shed", "roof_shed", {"kind": "shed"},
             "One slope; the end walls and the high wall rise to it"),
        Type("hidden", "Hidden", "roof_hidden", {"kind": "hidden"},
             "Low slopes of sheets behind a parapet, falling into a "
             "gutter — the modern house's roof"),
        # (0.15.0, B6 — on a rectangle)
        Type("butterfly", "Butterfly", "roof_butterfly", {"kind": "butterfly"},
             "Two slopes falling to a valley along the middle — high at the "
             "eaves (the walls rise to it)"),
        Type("mansard", "Mansard", "roof_mansard", {"kind": "mansard"},
             "On every side a steep slope, then a gentle hip roof over it — "
             "its «Break height» on the bar"),
        # one click: a hip roof over this level's walls when they are an
        # L (roof_l.py), a T, a U or any other plan (roof_any.py, 0.12.0 —
        # Hip / Gable «Over the walls» make them too)
        Type("lt", "L / T / U plan", "roof_lt",
             {"kind": "hip", "lplan": True},
             "One click: a hip roof over this level's walls, whatever their "
             "plan — L, T, U, oblique: hips outside, valleys inside"),
        # A PROFILE ROOF (PLANO_TELHADOS_2 R3, 06/12/2026 — roofprofile.py):
        # any section, its junctions dragged by their grips; the industrial
        # ones ready
        Type("profile", "Profile", "roof_profile", {"kind": "profile"},
             "Any section along the roof: drag its junctions' grips — a "
             "right-click on a slope splits it, merges it, glazes it"),
        Type("p_bays", "Bays", "roof_p_bays", _RPF.preset("bays"),
             "Two gable bays side by side, a valley between — one slope "
             "solid, the other glass (the school's)"),
        Type("p_saw", "Sawtooth", "roof_p_saw", _RPF.preset("saw"),
             "Four teeth: a gentle solid slope, an upright glass one — "
             "the factory's north light"),
        Type("p_monitor", "Monitor", "roof_p_monitor",
             _RPF.preset("monitor"),
             "A raised middle with glass sides over two slopes — light "
             "down the middle"),
        Type("p_bfly", "Butterfly series", "roof_p_bfly",
             _RPF.preset("bfly"),
             "Three butterflies side by side — a valley in each, its "
             "downpipes at their ends"),
        # the CURVED ones (R3 lot 2): any slope an arc — its Shape tab
        Type("p_vault", "Barrel vault", "roof_p_vault",
             _RPF.curved("vault"),
             "A half circle from wall to wall — the vault of a hall, a "
             "market, a hangar"),
        Type("p_segment", "Segmental arch", "roof_p_segment",
             _RPF.curved("segment"),
             "A flat arch, its rise an eighth of its span — the curved "
             "roof of a shed or a warehouse"),
        Type("p_csaw", "Curved sawtooth", "roof_p_csaw",
             _RPF.curved("csaw"),
             "Four teeth, each slope an arc, its glass upright"),
        # a TOWER's (PLANO_TELHADO_TORRE_VIGAS T, 09/12/2026 —
        # rooftower.py): over a round room — «Over the walls» makes one
        # by itself on a round wall
        Type("t_cone", "Cone", "roof_t_cone",
             {"kind": "tower", "tform": "cone", "tsides": 0, "slope": 55.0},
             "A round tower's spire, straight to its tip — «Over the walls» "
             "puts one on every round wall"),
        Type("t_bell", "Bell", "roof_t_bell",
             {"kind": "tower", "tform": "bell", "tsides": 0, "slope": 55.0},
             "The towers' bellcast spire: its sides curved in, flaring out "
             "at the eaves"),
        Type("t_dome", "Dome", "roof_t_dome",
             {"kind": "tower", "tform": "dome", "tsides": 0, "slope": 40.0},
             "A cupola, round over the top"),
        Type("t_oct", "Octagonal spire", "roof_t_oct",
             {"kind": "tower", "tform": "bell", "tsides": 8, "slope": 60.0},
             "Eight facets standing round the round wall, its hips drawn "
             "— a tall basket")) + \
        _CANOPY_TYPES + (
            # BY MARKET (markets.py — PLANO_TELHADO_CAMADAS 2c): its layers
            # and rafters, on the selected roofs and the next ones
            Type("rsolid", "Solid slab", "rk_solid", dict(MK.ROOF_SOLID),
                 "One solid slab, no layers — as a roof always was"),) +
        tuple(Type("r_" + m[0], m[1], "rk_" + m[0], MK.roof_set(m[0]), m[2])
              for m in MK.ROOFS),
        (Part("ridge", "Ridge along", (("long", "Long side"),
                                       ("short", "Short side")),
              lambda o: o.get("kind") == "gable"),
         # its COVERING (PLANO_TELHADOS_2 R2, 05/12/2026 — roofglass.py):
         # the same roof, glazing bars and glass on its slopes
         # (each kind its own: glass where it can be, METAL SHEETS where
         # they go — R3 lot 4; never a chip that does nothing)
         Part("cover", "Covering", (("solid", "Solid"), ("glass", "Glass"),
                                    ("metal", "Metal sheet")),
              lambda o: o.get("kind") in _GLASS_KINDS
              and o.get("kind") in _METAL_KINDS,
              tip="Glass: a frame of glazing bars with glass between on "
                  "every slope — its grid, colours and opaque panels in the "
                  "roof's window. Metal sheet: corrugated sheets on every "
                  "slope (a right-click on a slope: that one only)"),
         Part("cover", "Covering", (("solid", "Solid"), ("glass", "Glass")),
              lambda o: o.get("kind") in _GLASS_KINDS
              and o.get("kind") not in _METAL_KINDS,
              tip="Glass: a frame of glazing bars with glass between on "
                  "every slope — its grid, colours and opaque panels in the "
                  "roof's window; a pattern for the grid: Tools ▸ Patterns"),
         Part("cover", "Covering", (("solid", "Solid"),
                                    ("metal", "Metal sheet")),
              lambda o: o.get("kind") in _METAL_KINDS
              and o.get("kind") not in _GLASS_KINDS,
              tip="Metal sheet: corrugated sheets on every slope"),
         # a TOWER's (T — rooftower.py): tiles or metal with its standing
         # seams down to the tip; its sides and its finial
         Part("cover", "Covering", (("solid", "Clay tiles"),
                                    ("metal", "Metal")),
              lambda o: o.get("kind") == "tower",
              tip="Metal: a standing seam every 50 cm round the eaves, "
                  "down to the tip — the zinc of the towers"),
         Part("tsides", "Sides", ((0, "Smooth"), (6, "6"), (8, "8"),
                                  (12, "12"), (16, "16")),
              lambda o: o.get("kind") == "tower" and o.get("tform") != "dome",
              tip="Smooth: round, one surface. 6 to 16: faceted, its hips "
                  "drawn — standing round the round wall"),
         Part("tip", "Finial", (("none", "None"), ("ball", "Ball"),
                                ("spike", "Spike")),
              lambda o: o.get("kind") == "tower",
              tip="What stands on its tip"),
         Part("gon", "Glass on", (("all", "Every slope"), ("a", "One side"),
                                  ("b", "The other side")),
              lambda o: _glass(o) and o.get("kind") in ("gable", "butterfly"),
              tip="One side: opaque panels on the other — a north light"),
         Part("gop", "Opaque panels", (("none", "None"),
                                       ("eaves", "Band at the eaves"),
                                       ("ridge", "Band at the ridge"),
                                       ("rows", "Every other row")),
              _glass),
         Part("gend", "End walls", (("wall", "Wall"), ("glass", "Glass"),
                                    ("open", "Open")),
              lambda o: _glass(o) and o.get("kind") in (
                  "gable", "shed", "butterfly"),
              tip="A gable's triangles, a shed's ends and high wall: wall, "
                  "glass with the same grid, or open"),
         _size("ga", "Panes along", 0.30, 3.00, 0.05, 1.25,
               (0.60, 0.90, 1.00, 1.25, 1.50), _glass,
               tip="About how wide each pane is along the eaves — whole, "
                   "equal panes"),
         _size("gu", "Panes up", 0.30, 3.00, 0.05, 1.00,
               (0.60, 0.80, 1.00, 1.20, 1.50), _glass,
               tip="About how long each pane is up the slope"),
         _size("gw", "Bar width", 0.02, 0.20, 0.005, 0.05,
               (0.04, 0.05, 0.06, 0.08, 0.10), _glass),
         _size("gd", "Bar depth", 0.03, 0.30, 0.01, 0.10,
               (0.06, 0.08, 0.10, 0.12, 0.15), _glass),
         Part("slopes", "Slopes", ((1, "One"), (2, "Two")),
              lambda o: o.get("kind") == "hidden"),
         # a CANOPY's (R4): what holds it, how far out, its slope
         Part("csup", "Held by", (("cantilever", "The wall alone"),
                                  ("brackets", "Knee braces"),
                                  ("rods", "Tie rods"), ("posts", "Posts")),
              lambda o: _canopy(o) and o.get("ccov") != "slats",
              dflt=lambda o: _CANOPY_SUP.get(o.get("ccov"), "cantilever"),
              tip="Drawn on the ground (no wall): always on its posts"),
         _size("cproj", "Projection", 0.30, 6.00, 0.05, 1.20,
               (0.60, 0.90, 1.20, 1.50, 2.00, 3.00), _canopy,
               tip="How far out of the wall it reaches"),
         _size("cslope", "Slope", 0.0, 15.0, 0.5, 2.0,
               (0.0, 2.0, 5.0, 10.0, 15.0), _canopy, unit="°",
               tip="Falling outwards — metal sheets at least 3°"),
         # a PROFILE roof's (R3): its bays and its end walls
         Part("rep", "Bays", ((1, "1"), (2, "2"), (3, "3"), (4, "4"),
                              (6, "6")),
              lambda o: o.get("kind") == "profile", dflt=lambda o: 1,
              tip="The section side by side this many times, across the "
                  "roof — each as wide"),
         Part("pend", "End walls", (("wall", "Wall"), ("glass", "Glass"),
                                    ("open", "Open")),
              lambda o: o.get("kind") == "profile", dflt=lambda o: "wall",
              tip="Under the section at both ends: wall, glass with the "
                  "same grid, or open"),
         Part("fall", "Falls to", (("right", "This side"),
                                   ("left", "The other side")),
              lambda o: o.get("kind") == "shed" or (
                  o.get("kind") == "hidden" and int(o.get("slopes", 2)) == 1)),
         # its GUTTERS and DOWNPIPES (PLANO_TELHADOS_2 R6, 05/12/2026 —
         # roofdrain.py, Pro): on the selected roofs and the next ones
         *(() if edition.lite() else (
             Part("gtr", "Gutter", (("none", "None"), ("half", "Half-round"),
                                    ("box", "Box")), _eaves,
                  tip="Along every eave, mitred at the corners, falling "
                      "0.5 % to its downpipes — one every 10 m, at the "
                      "corners. More, fewer: the roof bar's «Gutters», a "
                      "click on the gutter"),
             _size("gtw", "Gutter width", 0.08, 0.40, 0.005, 0.15,
                   (0.10, 0.125, 0.15, 0.20), _gutter_on),
             Part("dpa", "Downpipes", (("auto", "Auto"), ("none", "None")),
                  _drains, dflt=_dp_default,
                  tip="Auto: one every 10 m of gutter, at its ends and "
                      "corners, down the wall to the ground. A hidden roof, "
                      "a flat one behind a parapet: through the parapet; a "
                      "butterfly: at its valley's ends"),
             _size("dpd", "Downpipe ⌀", 0.05, 0.20, 0.005, 0.08,
                   (0.06, 0.075, 0.08, 0.10, 0.125),
                   lambda o: _drains(o) and o.get("dpa", _dp_default(o))
                   != "none"))),
         Part("pauto", "Parapet height (Auto = just hides the roof)",
              ((True, "Auto"), (False, "Typed")),
              lambda o: o.get("kind") == "hidden"),
         # its measures on bars, as the walls' and the low walls' (his ask,
         # 2026-10-18 — before, only the options bar and «Sizes & details»)
         _size("slope", "Slope", 3.0, 60.0, 0.5, 30.0,
               (10.0, 15.0, 22.5, 30.0, 35.0, 45.0),
               lambda o: o.get("kind") not in ("flat", "profile",
                                                "canopy"),
               unit="°",
               tip="Drag: the selected roofs follow — it pulls to the usual "
                   "slopes; Shift = 0.1° by 0.1°. Double click: 30°"),
         _size("overhang", "Overhang", 0.0, 1.50, 0.05, 0.50,
               (0.30, 0.50, 0.60, 0.80, 1.00),
               lambda o: o.get("kind") not in ("hidden", "canopy")),
         _size("mh", "Break height", 0.30, 4.00, 0.05, 1.20,
               (0.80, 1.00, 1.20, 1.50, 2.00),
               lambda o: o.get("kind") == "mansard",
               tip="How high the steep lower part rises over the walls"),
         _size("t", "Thickness", 0.05, 0.60, 0.01, 0.20,
               (0.10, 0.15, 0.20, 0.25, 0.30),
               lambda o: o.get("kind") != "canopy" or o.get("ccov",
                                                           "slab") == "slab"),
         _size("parapet", "Parapet", 0.0, 2.00, 0.05, 1.00,
               (0.0, 0.50, 1.00, 1.10),
               lambda o: o.get("kind") == "flat" or (
                   o.get("kind") == "hidden" and not o.get("pauto", True))))),
    # A RAISED FLOOR (#32, Sept — 01/12/2026, Pro): the Footing tool's
    # library — the ground floor that high over the highest ground under
    # its outside walls (the project's «Ground floor level»); «Other
    # height…»: the project window, its «Raised floor» fold
    **({} if edition.lite() else {"footing": Shelf("Raised floor", tuple(
        Type(f"rf_{k}", lab, f"raised_{k}", {"_raised": h}, tip)
        for k, h, lab, tip in RAISED_CARDS) + (
        Type("rf_more", "Other height…", "raised_more", {"_raised": "more"},
             "Any height, the foundation Auto / Off and how deep it goes "
             "into the ground: the project window, «Raised floor»"),))}),
}

#: the «Building elements» (the left section, not phases): set up in the
#: library — type and details as cards / chips, then a preview; their sizes
#: and levels in their own window (his call, 2026-10-09)
BUILDING_ELEMENTS = ("stair", "ramp")

#: an option whose RECORD key is another (a column's «section» is its
#: record's «shape»)
REC_KEYS = {"column": {"section": "shape"},
            # a wall's TYPE (0.15.0): the option «wtype», the record «type»
            "wall": {"wtype": "type"},
            # a window's SHAPE (2026-10-31): its option «shape» is how it
            # is drawn (on a wall)
            "window": {"oshape": "shape"},
            # an empty Opening's too (László #117, 23/11/2026)
            "void": {"oshape": "shape"}}

#: the libraries with YOUR types, and the option that keeps the one picked
#: (a slab's: «stype», its record's too — slab layers, 2026-10-23)
TYPE_OPT = {"wall": "wtype", "slab": "stype", "profile": "profile",
            # his own ROOF PROFILES (R3 lot 2, 06/12/2026 — roofuser.py)
            "roof": "rprof",
            # his own PATTERNS (P2, 29/11/2026): the pattern picked is «id»
            "pattern": "id"}


def rec_changes(key: str, changes: dict) -> dict:
    m = REC_KEYS.get(key, {})
    return {m.get(k, k): v for k, v in changes.items()}


def _same(a, b) -> bool:
    if a in (None, "") and b in (None, ""):     # no type / no layers alike
        return True
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-6
    return a == b


#: an option a record may lack, and what it then is (a door before the
#: arch: square)
UNSET = {"cbase": "none", "ccap": "none", "sec": "rect",
         "top": "square", "oshape": "rect", "louvred": False, "bars_x": 0,
         "bars_z": 0, "top_h": 0.0, "lw1": 0.0, "lw2": 0.0, "lw3": 0.0,
         "garage": "sectional", "leaf": "solid", "leaves": 1,
         "pocket": False, "side": "none",
         # (#31: a door's glass and sidelight panes unset)
         "glass": "clear", "side_n": 1,
         # a wall without boards' relief (clad.py)
         "clad": "none"}
#: a card's value that its variants still fit: a «solid» leaf is also a
#: panelled or a half-glass one (the Swing card stays lit, 2026-10-27)
ALIKE = {("leaf", "solid"): ("solid", "panels", "half", "shaker",
                             "hpanels", "vpanels")}


def current_type(shelf: Shelf, opts: dict) -> str | None:
    """The type the options are (the first that fits); None = sizes of
    one's own. Two that fit: the one that says MORE wins (the roofs' «L
    plan» = Hip + L, 2026-10-16); equal: the first."""
    best, best_score = None, (0, 0)
    for t in shelf.types:
        if t.key == "rsolid" or t.key.startswith("r_"):
            continue      # (a roof's «By market» card: never its type —
            # «Gable» stays lit, and its name in the quantities)
        if t.set is not None and all(
                _same(opts.get(k, UNSET.get(k)), v)
                or (not isinstance(v, (dict, list))  # (a dict can't be a key)
                    and opts.get(k) in ALIKE.get((k, v), ()))
                for k, v in t.set.items()):
            # (equal: the one that fits EXACTLY — a panelled door is the
            # Panelled card, not Swing that only «alike» fits, 04/11/2026)
            score = (len(t.set), sum(
                1 for k, v in t.set.items()
                if _same(opts.get(k, UNSET.get(k)), v)))
            if best is None or score > best_score:
                best, best_score = t, score
    return best.key if best is not None else None


# ---- the pictures ------------------------------------------------------------------
def _pen(c=INK, w=4.0, dash=False) -> QPen:
    p = QPen(c, w)
    p.setCapStyle(Qt.RoundCap)
    p.setJoinStyle(Qt.RoundJoin)
    if dash:
        p.setStyle(Qt.DashLine)
    return p


def _wall_stubs(p, y=70, a=22, b=74) -> None:
    p.setPen(_pen(INK, 8))
    p.drawLine(QPointF(6, y), QPointF(a, y))
    p.drawLine(QPointF(b, y), QPointF(90, y))


def _door_swing(p) -> None:
    _wall_stubs(p)
    p.setPen(_pen(ACCENT, 5))
    p.drawLine(QPointF(22, 70), QPointF(22, 18))
    p.setPen(_pen(ACCENT, 3, True))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(-30, 18, 104, 104), 0, 90 * 16)


def _door_sliding(p) -> None:
    _wall_stubs(p)
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(18, 56, 40, 7))
    p.setBrush(INK)
    p.drawRect(QRectF(46, 46, 40, 7))
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(30, 34), QPointF(66, 34))
    p.drawLine(QPointF(58, 27), QPointF(66, 34))
    p.drawLine(QPointF(58, 41), QPointF(66, 34))


def _door_glass(p) -> None:
    """A glazed sliding door, front view: two panes in slim dark frames,
    one sliding over the other."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(150)
    p.setPen(_pen(INK, 4))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(10, 12, 76, 76))            # the opening's frame
    p.setPen(_pen(QColor("#3b4046"), 3))
    p.setBrush(glass)
    p.drawRect(QRectF(16, 18, 36, 64))
    p.drawRect(QRectF(44, 18, 36, 64))
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(66, 50), QPointF(34, 50))
    p.drawLine(QPointF(41, 43), QPointF(34, 50))
    p.drawLine(QPointF(41, 57), QPointF(34, 50))


def _door_shop(p) -> None:
    """A shopfront, front view: a sign band, fixed panes either side of a
    glazed double door, a transom over it."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(150)
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawRect(QRectF(8, 10, 80, 12))                 # the sign band
    p.setPen(_pen(QColor("#3b4046"), 3))
    p.setBrush(glass)
    for x0, x1 in ((10, 30), (66, 86)):               # fixed panes
        p.drawRect(QRectF(x0, 26, x1 - x0, 60))
    p.drawRect(QRectF(32, 26, 32, 14))                # the transom
    p.setPen(_pen(ACCENT, 3))
    p.drawRect(QRectF(32, 42, 16, 44))                # the door's leaves
    p.drawRect(QRectF(48, 42, 16, 44))
    p.drawLine(QPointF(45, 58), QPointF(45, 72))      # handles
    p.drawLine(QPointF(51, 58), QPointF(51, 72))


def _door_garage(p) -> None:
    """A sectional garage door, front view: wide and low, horizontal
    panels, a handle."""
    p.setPen(_pen(INK, 4))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(8, 26, 80, 62))                 # the opening
    p.setPen(_pen(ACCENT, 3))
    for y in (41, 56, 71):                            # the panels' joints
        p.drawLine(QPointF(10, y), QPointF(86, y))
    p.setPen(_pen(INK, 3))
    p.drawLine(QPointF(42, 80), QPointF(54, 80))      # the handle


def _door_arched(p) -> None:
    path = QPainterPath(QPointF(26, 88))
    path.lineTo(26, 40)
    path.arcTo(QRectF(26, 18, 44, 44), 180, -180)
    path.lineTo(70, 88)
    p.setPen(_pen(DIM, 5))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


def _win_fixed(p) -> None:
    _wall_stubs(p, 48, 20, 76)
    p.setPen(_pen(ACCENT, 4))
    p.drawLine(QPointF(20, 38), QPointF(20, 58))
    p.drawLine(QPointF(76, 38), QPointF(76, 58))
    p.drawLine(QPointF(20, 44), QPointF(76, 44))
    p.drawLine(QPointF(20, 52), QPointF(76, 52))


def _win_shop(p) -> None:
    """A shop window, front view: fixed panes from the floor, a bar across
    with glass over it."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(150)
    p.setPen(_pen(QColor("#3b4046"), 3))
    p.setBrush(glass)
    for x0, x1 in ((10, 36), (36, 62), (62, 88)):
        p.drawRect(QRectF(x0, 14, x1 - x0, 18))       # over the bar
        p.drawRect(QRectF(x0, 34, x1 - x0, 54))
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(10, 33), QPointF(88, 33))      # the bar across


def _win_sliding(p) -> None:
    _wall_stubs(p, 48, 20, 76)
    p.setPen(_pen(DIM, 4))
    p.drawLine(QPointF(20, 43), QPointF(54, 43))
    p.drawLine(QPointF(42, 53), QPointF(76, 53))


def _win_casement(p) -> None:
    _wall_stubs(p, 60, 20, 76)
    p.setPen(_pen(DIM, 4))
    p.drawLine(QPointF(20, 60), QPointF(36, 26))
    p.drawLine(QPointF(76, 60), QPointF(60, 26))


def _win_awning(p) -> None:
    """Side view: the wall cut, the leaf hinged at its top, tilted out."""
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(40, 10, 16, 18))            # the wall over it
    p.drawRect(QRectF(40, 70, 16, 18))            # and under it
    p.setPen(_pen(DIM, 4))
    p.drawLine(QPointF(48, 30), QPointF(66, 66))  # the leaf, tilted out
    p.setPen(_pen(DIM, 2))
    p.drawLine(QPointF(48, 30), QPointF(48, 68))  # where it closes


def _win_pivot(p) -> None:
    """Side view: the wall cut, 4 panes each turned on its middle."""
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(40, 10, 16, 18))
    p.drawRect(QRectF(40, 70, 16, 18))
    p.setPen(_pen(DIM, 4))
    for zc in (35, 45, 55, 65):
        p.drawLine(QPointF(43, zc - 4), QPointF(53, zc + 4))


def _win_hung(p) -> None:
    """A sash window, from the front (the opening window's type chip)."""
    from . import cardpics as CP
    CP.window(p, "hung")


def _wall(p, t) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(48 - t / 2, 10, t, 76))
    p.setPen(_pen(INK, 2.5))
    p.drawLine(QPointF(14, 86), QPointF(82, 86))


def _wall_look(p, look: str) -> None:
    """A plain wall's card: its face seen, as it is made (brick courses,
    blocks, boards…), on its floor."""
    x0, x1, y0, y1 = 16.0, 80.0, 14.0, 84.0
    face = {"render": QColor("#e9e4da"), "concrete": QColor("#a3a39d"),
            "brick": QColor("#b0533a"), "block": QColor("#b3b3ad"),
            "boards_v": QColor("#c99a62"), "boards_h": QColor("#bf8c55"),
            "glass_block": QColor("#b5d7d6")}.get(look, ACCENT)
    p.setPen(Qt.NoPen)
    p.setBrush(face)
    p.drawRect(QRectF(x0, y0, x1 - x0, y1 - y0))
    line = QColor("#3b4046")
    if look in ("brick", "block"):
        h, w = (7.0, 14.0) if look == "brick" else (10.0, 21.0)
        p.setPen(_pen(QColor("#efe9e0") if look == "brick" else line, 1.4))
        y, row = y0 + h, 0
        while y < y1 - 0.5:
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
            y += h
        y, row = y0, 0
        while y < y1 - 0.5:
            x = x0 + (w / 2 if row % 2 else w)
            while x < x1 - 0.5:
                p.drawLine(QPointF(x, y), QPointF(x, min(y + h, y1)))
                x += w
            y += h
            row += 1
    elif look == "concrete":                  # the form-tie holes
        p.setPen(Qt.NoPen)
        p.setBrush(line)
        for y in (30, 54, 76):
            for x in (26, 48, 70):
                p.drawEllipse(QPointF(x, y), 1.6, 1.6)
        p.setPen(_pen(QColor("#8c8c86"), 1.2))
        for y in (42, 66):
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
    elif look == "boards_v":                  # battens over the joints
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#8a5f33"))
        for x in (24, 40, 56, 72):
            p.drawRect(QRectF(x - 2, y0, 4, y1 - y0))
    elif look == "boards_h":                  # lap siding: a shadow each
        p.setPen(_pen(QColor("#7a5430"), 2.2))
        y = y0 + 9
        while y < y1:
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
            y += 9
    elif look == "glass_block":
        p.setPen(_pen(QColor("#f4fbfb"), 2.0))
        for x in (32, 48, 64):
            p.drawLine(QPointF(x, y0), QPointF(x, y1))
        for y in (30, 46, 62, 78):
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
    p.setPen(_pen(INK, 2.5))
    p.drawLine(QPointF(8, 86), QPointF(88, 86))


def _wall_grid_stagger(p, panels: bool) -> None:
    """A STAGGERED grid wall's card (#31 B3): the transoms high and low in
    turn (an opaque panel under them: ``panels``)."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(150)
    p.setPen(Qt.NoPen)
    p.setBrush(DIM)
    p.drawRect(QRectF(6, 10, 84, 9))                     # the beam
    p.drawRect(QRectF(6, 19, 9, 67))                     # the columns
    p.drawRect(QRectF(81, 19, 9, 67))
    x0, x1, y0, y1 = 15.0, 81.0, 19.0, 86.0
    cols = 5
    xs = [x0 + (x1 - x0) * i / cols for i in range(cols + 1)]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        t = (70.0 if panels else 62.0) if i % 2 == 0 else \
            (78.0 if panels else 44.0)
        p.setPen(Qt.NoPen)
        p.setBrush(glass)
        p.drawRect(QRectF(a, y0, b - a, t - y0))
        p.setBrush(QColor("#e9e6df") if panels else glass)
        p.drawRect(QRectF(a, t, b - a, y1 - t))
        p.setPen(_pen(ACCENT, 2.6))
        p.drawLine(QPointF(a, t), QPointF(b, t))
    p.setPen(_pen(ACCENT, 2.6))
    p.setBrush(Qt.NoBrush)
    for x in xs:
        p.drawLine(QPointF(x, y0), QPointF(x, y1))
    p.drawRect(QRectF(x0, y0, x1 - x0, y1 - y0))


def _wall_grid(p, model: str) -> None:
    """A grid wall's card: two columns, the beam over them, the frame
    between — panel, awning windows and glass (Industrial) or all glass."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(150)
    p.setPen(Qt.NoPen)
    p.setBrush(DIM)
    p.drawRect(QRectF(6, 10, 84, 9))                     # the beam
    p.drawRect(QRectF(6, 19, 9, 67))                     # the columns
    p.drawRect(QRectF(81, 19, 9, 67))
    x0, x1, y0, y1 = 15.0, 81.0, 19.0, 86.0
    cols = 3
    xs = [x0 + (x1 - x0) * i / cols for i in range(cols + 1)]
    if model == "industrial":
        rows = [(y0, 56.0, "glass"), (56.0, 70.0, "awning"),
                (70.0, y1, "panel")]
    elif model == "office":
        rows = [(y0, 64.0, "glass"), (64.0, y1, "panel")]
    elif model in ("storefront", "partition"):
        rows = [(y0, 36.0, "glass"), (36.0, y1, "glass")]
    elif model == "living":
        rows = [(y0, y1, "glass")]
    elif model == "vent":
        rows = [(y0, 44.0, "louvre"), (44.0, 70.0, "glass"),
                (70.0, y1, "glass")]
    elif model == "jali":
        rows = [(y0, 70.0, "pattern"), (70.0, y1, "panel")]
    else:
        rows = [(y0, 52.0, "glass"), (52.0, y1, "glass")]
    for a, b in zip(xs, xs[1:]):
        for top, bot, fill in rows:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#e9e6df") if fill == "panel" else
                       QColor("#bdb6aa") if fill == "pattern" else glass)
            p.drawRect(QRectF(a, top, b - a, bot - top))
            if fill == "pattern":                # a cobogó's round holes
                p.setBrush(QColor("#4a4f56"))
                n = max(2, int((b - a) / 6))
                d = (b - a) / n
                y = top + d / 2
                while y + d / 2 <= bot + 1e-6:
                    for k in range(n):
                        p.drawEllipse(QPointF(a + d * (k + 0.5), y),
                                      d * 0.32, d * 0.32)
                    y += d
            if fill == "awning":                 # hinged at the top
                p.setPen(_pen(INK, 1.4, True))
                p.drawLine(QPointF(a + 2, top + 2), QPointF((a + b) / 2,
                                                            bot - 2))
                p.drawLine(QPointF(b - 2, top + 2), QPointF((a + b) / 2,
                                                            bot - 2))
    if model == "vent":                          # the louvre's slats
        p.setPen(_pen(INK, 1.2))
        for k in range(1, 6):
            y = y0 + (44.0 - y0) * k / 6
            p.drawLine(QPointF(x0 + 2, y), QPointF(x1 - 2, y))
    p.setPen(_pen(ACCENT, 2.6))
    p.setBrush(Qt.NoBrush)
    for x in xs:
        if model == "vent" and x not in (xs[0], xs[-1]):
            # (the sliding row: no mullions)
            p.drawLine(QPointF(x, y0), QPointF(x, 44.0))
            p.drawLine(QPointF(x, 70.0), QPointF(x, y1))
            continue
        p.drawLine(QPointF(x, y0), QPointF(x, y1))
    for _t, bot, _f in rows[:-1]:
        p.drawLine(QPointF(x0, bot), QPointF(x1, bot))
    p.drawRect(QRectF(x0, y0, x1 - x0, y1 - y0))
    if model in ("storefront", "partition", "living"):
        # the door in the middle pane, down to the floor
        a, b = xs[1], xs[2]
        top = y0 + 3 if model == "living" else 39.0
        p.setPen(_pen(INK, 2.2))
        p.drawRect(QRectF(a + 3, top, b - a - 6, y1 - top - 1))
        if model == "storefront":
            p.drawLine(QPointF((a + b) / 2, top), QPointF((a + b) / 2,
                                                          y1 - 1))
        elif model == "living":                  # it slides
            p.setPen(_pen(INK, 1.4))
            ym = (top + y1) / 2
            p.drawLine(QPointF(a + 7, ym), QPointF(b - 7, ym))
            p.drawLine(QPointF(a + 7, ym), QPointF(a + 11, ym - 3))
            p.drawLine(QPointF(a + 7, ym), QPointF(a + 11, ym + 3))


def _wall_curtain(p) -> None:
    """Glass floor to floor: mullions, a dark band at each floor."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(150)
    p.setPen(_pen(QColor("#3b4046"), 3))
    p.setBrush(glass)
    for x0 in (14, 37, 60):
        p.drawRect(QRectF(x0, 16, 23, 30))
        p.drawRect(QRectF(x0, 54, 23, 30))
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(12, 46, 72, 8))                  # the band at a floor


def _col_rect(p) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(30, 26, 36, 44))
    p.setPen(_pen(INK, 2, True))
    p.drawLine(QPointF(10, 48), QPointF(86, 48))
    p.drawLine(QPointF(48, 10), QPointF(48, 86))


def _col_round(p) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawEllipse(QPointF(48, 48), 22, 22)
    p.setPen(_pen(INK, 2, True))
    p.drawLine(QPointF(10, 48), QPointF(86, 48))
    p.drawLine(QPointF(48, 10), QPointF(48, 86))


def _col_section(p, what) -> None:
    """A shaped column seen from above, as built, as big as the card holds
    it (a steel one's web a line at least)."""
    from PySide6.QtGui import QPolygonF

    from . import sectionshape as SS
    prof = column_prof(what)
    x0, y0, x1, y1 = SS.box(prof)
    k = 52.0 / max(x1 - x0, y1 - y0)
    p.setPen(_pen(ACCENT, 3.0 if isinstance(what, str) else 1.5))
    p.setBrush(ACCENT)
    p.drawPolygon(QPolygonF([QPointF(48 + x * k, 48 - y * k)
                             for x, y in SS.fine(prof)]))
    # (its axes round it only: over a steel web they hid it)
    p.setPen(_pen(INK, 2, True))
    w, h = (x1 - x0) * k / 2 + 5, (y1 - y0) * k / 2 + 5
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        p.drawLine(QPointF(48 + sx * w, 48 + sy * h),
                   QPointF(48 + sx * 42, 48 + sy * 42))


def _beam(p, w, h) -> None:
    """A beam's section under its slab."""
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawRect(QRectF(8, 20, 80, 10))
    p.setBrush(ACCENT)
    p.drawRect(QRectF(48 - w / 2, 20, w, h))


def _beam_sec(p, e: dict) -> None:
    """A shaped beam's section under its slab (seen from its end, a cm a
    pixel — as the rectangles'): beamshape's bands, as built."""
    from . import beamshape as BS
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawRect(QRectF(8, 20, 80, 10))
    k, depth = 100.0, float(e["h"])
    foot = 30 + depth * k

    def z(a):
        return a[1] if a[0] == "b" else depth - a[1]
    path = QPainterPath()
    for lo, hi, zl, zh in BS.bands(e):
        path.addRect(QRectF(48 - hi * k, foot - z(zh) * k, (hi - lo) * k,
                            (z(zh) - z(zl)) * k))
    p.setBrush(ACCENT)
    p.drawPath(path.simplified())


def _block(p) -> None:
    """A box in perspective — a block on the floor."""
    p.setPen(_pen(INK, 3.0))
    p.setBrush(Qt.NoBrush)
    front = [QPointF(14, 40), QPointF(62, 40), QPointF(62, 76), QPointF(14, 76)]
    top = [QPointF(14, 40), QPointF(34, 22), QPointF(82, 22), QPointF(62, 40)]
    side = [QPointF(62, 40), QPointF(82, 22), QPointF(82, 58), QPointF(62, 76)]
    from PySide6.QtGui import QPolygonF
    p.setBrush(ACCENT)
    p.drawPolygon(QPolygonF(top))
    p.setBrush(Qt.NoBrush)
    p.drawPolygon(QPolygonF(front))
    p.drawPolygon(QPolygonF(side))


def _raised(p, h: float, dim: bool = False) -> None:
    """A RAISED FLOOR (#32): the house's floor ``h`` m over the ground, a
    foundation wall (the accent) under each outside wall, into the ground;
    ``dim``: its height's arrow («Other height…»)."""
    g = 78.0                                       # the ground
    f = g - 6.0 - h * 40.0                         # the floor's top
    p.setPen(_pen(DIM, 2.0))
    p.drawLine(QPointF(4, g), QPointF(92, g))
    for x in range(10, 96, 10):                    # the earth's hatch
        p.drawLine(QPointF(x, g + 2), QPointF(x - 6, g + 10))
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)                             # the foundation walls
    for x in (14, 74):
        p.drawRect(QRectF(x, f, 8, g + 7 - f))
    p.setBrush(INK)
    p.drawRect(QRectF(14, f - 6, 68, 6))           # the floor slab
    for x in (14, 74):                             # the walls
        p.drawRect(QRectF(x, 12, 8, f - 18))
    if dim:
        p.setPen(_pen(ACCENT, 2.0))
        x = 88
        p.drawLine(QPointF(x, f), QPointF(x, g))
        for y, s in ((f, 1), (g, -1)):
            p.drawLine(QPointF(x, y), QPointF(x - 4, y + 5 * s))
            p.drawLine(QPointF(x, y), QPointF(x + 4, y + 5 * s))


def _ceiling(p) -> None:
    """The slab over, a thin board hung under it (the plenum between)."""
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawRect(QRectF(8, 14, 80, 10))                # the slab
    p.setPen(_pen(DIM, 2.0))
    for x in (24, 72):                               # the hangers
        p.drawLine(QPointF(x, 24), QPointF(x, 46))
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(8, 46, 80, 5))                 # the ceiling board


def _slab_layers(p, layers, top_colour: str) -> None:
    """A slab with layers in section: its top finish (``top_colour``), the
    other finishes light, the core dark — on two walls."""
    tot = sum(la["t"] for la in layers)
    y = 22.0
    for i, la in enumerate(layers):
        dh = 40.0 * la["t"] / tot
        p.setPen(Qt.NoPen)
        p.setBrush(INK if la["role"] == "core" else
                   QColor(top_colour) if i == 0 else QColor("#d9d4c7"))
        p.drawRect(QRectF(8, y, 80, max(dh, 2.5)))
        y += max(dh, 2.5)
    p.setBrush(INK)
    for x in (16, 72):
        p.drawRect(QRectF(x, y, 8, 88 - y))


def _slab(p, t) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRect(QRectF(8, 40 - t / 2, 80, t))
    p.setBrush(INK)
    for x in (16, 72):
        p.drawRect(QRectF(x, 40 + t / 2, 8, 40 - t / 2))


def _stair_straight(p) -> None:
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(34, 8, 28, 80))
    p.setPen(_pen(ACCENT, 2.5))
    for k in range(1, 8):
        y = 8 + k * 10
        p.drawLine(QPointF(34, y), QPointF(62, y))


def _stair_l(p) -> None:
    path = QPainterPath(QPointF(16, 88))
    for x, y in ((16, 14), (82, 14), (82, 40), (42, 40), (42, 88)):
        path.lineTo(x, y)
    path.closeSubpath()
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.setPen(_pen(ACCENT, 2.5))
    for y in (50, 60, 70, 80):
        p.drawLine(QPointF(16, y), QPointF(42, y))
    for x in (52, 62, 72):
        p.drawLine(QPointF(x, 14), QPointF(x, 40))


def _stair_u(p) -> None:
    path = QPainterPath(QPointF(12, 88))
    for x, y in ((12, 12), (84, 12), (84, 88), (58, 88), (58, 38),
                 (38, 38), (38, 88)):
        path.lineTo(x, y)
    path.closeSubpath()
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.setPen(_pen(ACCENT, 2.5))
    for y in (48, 58, 68, 78):
        p.drawLine(QPointF(12, y), QPointF(38, y))
        p.drawLine(QPointF(58, y), QPointF(84, y))


def _ramp(p, kind) -> None:
    """A ramp's outline in plan — the stair's, without its steps — and
    the way it climbs."""
    outline = {"straight": ((34, 8), (62, 8), (62, 88), (34, 88)),
               "L": ((16, 88), (16, 14), (82, 14), (82, 40), (42, 40),
                     (42, 88)),
               "U": ((12, 88), (12, 12), (84, 12), (84, 88), (58, 88),
                     (58, 38), (38, 38), (38, 88))}[kind]
    path = QPainterPath(QPointF(*outline[0]))
    for x, y in outline[1:]:
        path.lineTo(x, y)
    path.closeSubpath()
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    x = {"straight": 48, "L": 29, "U": 25}[kind]
    p.setPen(_pen(ACCENT, 3.5))
    p.drawLine(QPointF(x, 82), QPointF(x, 52))
    p.drawLine(QPointF(x - 6, 60), QPointF(x, 52))
    p.drawLine(QPointF(x + 6, 60), QPointF(x, 52))


def _house(p, top=54) -> None:
    """A house's walls, seen from the front: the roofs sit on them."""
    p.setPen(_pen(INK, 3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(22, top, 52, 86 - top))


def _poly(p, pts, color=ACCENT, fill=True, w=3.0, dash=False) -> None:
    path = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        path.lineTo(x, y)
    if fill:
        path.closeSubpath()
    p.setPen(_pen(color, w, dash))
    p.setBrush(color if fill else Qt.NoBrush)
    p.drawPath(path)


def _roof(p, kind) -> None:
    if kind == "gable":
        _house(p)
        _poly(p, [(12, 58), (48, 22), (84, 58), (78, 58), (48, 30),
                  (18, 58)])
    elif kind == "hip":
        _house(p)
        _poly(p, [(12, 58), (34, 30), (62, 30), (84, 58)])
    elif kind == "flat":
        _house(p, 46)
        _poly(p, [(18, 40), (78, 40), (78, 46), (18, 46)])
    elif kind == "shed":
        _house(p, 50)
        _poly(p, [(12, 54), (84, 26), (84, 32), (12, 60)])
    elif kind == "hidden":
        _house(p, 36)                            # the parapet: walls go on up
        _poly(p, [(30, 56), (70, 44)], ACCENT, False, 4)   # the sheets
        p.setPen(_pen(DIM, 2, True))
        p.drawLine(QPointF(22, 36), QPointF(74, 36))
        _poly(p, [(26, 54), (26, 62), (34, 62), (34, 54)], INK, False, 2.5)
    elif kind == "butterfly":                    # (0.15.0: no longer «soon»)
        _house(p, 40)
        _poly(p, [(12, 28), (48, 44), (84, 28), (84, 34), (48, 50),
                  (12, 34)])
    elif kind == "mansard":
        _house(p)
        _poly(p, [(12, 58), (22, 34), (34, 26), (62, 26), (74, 34),
                  (84, 58), (78, 58), (69, 37), (59, 32), (37, 32),
                  (27, 37), (18, 58)])
    elif kind.startswith("p_") or kind == "profile":
        _profile_pic(p, kind)                    # (R3)
    elif kind.startswith("t_"):                  # (T) a round tower's
        p.setPen(_pen(INK, 3))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(32, 56, 32, 30))       # its round wall, side on
        if kind in ("t_dome", "t_bell"):
            path = QPainterPath(QPointF(24, 58))
            if kind == "t_dome":
                path.cubicTo(QPointF(24, 22), QPointF(72, 22),
                             QPointF(72, 58))
            else:
                path.quadTo(QPointF(42, 52), QPointF(48, 8))
                path.quadTo(QPointF(54, 52), QPointF(72, 58))
            path.closeSubpath()
            p.setPen(_pen(ACCENT, 3))
            p.setBrush(ACCENT)
            p.drawPath(path)
        else:
            _poly(p, [(24, 58), (48, 8), (72, 58)])
        if kind == "t_oct":                      # its hips
            p.setPen(_pen(INK, 2))
            p.drawLine(QPointF(48, 8), QPointF(40, 58))
            p.drawLine(QPointF(48, 8), QPointF(56, 58))
    else:                                        # an L plan
        _poly(p, [(14, 14), (82, 14), (82, 44), (44, 44), (44, 84),
                  (14, 84)], DIM, False, 4)
        p.setPen(_pen(DIM, 2.5))
        p.drawLine(QPointF(29, 29), QPointF(67, 29))
        p.drawLine(QPointF(29, 29), QPointF(29, 70))


def _canopy_pic(p, cov) -> None:
    """A CANOPY's card (R4): the wall seen from the side, its door, the
    canopy out over it — and what holds it."""
    if cov == "slats":                              # a pergola, its slats
        p.setPen(_pen(INK, 4))
        p.drawLine(QPointF(20, 86), QPointF(20, 40))
        p.drawLine(QPointF(76, 86), QPointF(76, 40))
        _poly(p, [(12, 34), (84, 34), (84, 40), (12, 40)], DIM)
        for x in range(16, 84, 9):
            _poly(p, [(x, 26), (x + 4, 26), (x + 4, 34), (x, 34)])
        return
    p.setPen(_pen(INK, 7))                          # the wall
    p.drawLine(QPointF(14, 88), QPointF(14, 8))
    p.setPen(_pen(DIM, 2.5, True))                  # its door's head
    p.drawLine(QPointF(18, 52), QPointF(30, 52))
    drop = {"slab": 2, "glass": 5, "metal": 9}.get(cov, 2)
    y0 = 40
    if cov == "glass":
        _poly(p, [(18, y0), (82, y0 + drop), (82, y0 + drop + 3),
                  (18, y0 + 3)], QColor("#8fc3dd"))
        p.setPen(_pen(INK, 2))                      # its tie rod
        p.drawLine(QPointF(80, y0 + drop), QPointF(18, 12))
    elif cov == "metal":
        _poly(p, [(18, y0), (82, y0 + drop), (82, y0 + drop + 4),
                  (18, y0 + 4)])
        p.setPen(_pen(INK, 2.5))                    # its knee brace
        p.drawLine(QPointF(18, y0 + 34), QPointF(50, y0 + 4 + drop / 2))
    else:
        _poly(p, [(18, y0), (82, y0 + drop), (82, y0 + drop + 8),
                  (18, y0 + 8)])


def _profile_pic(p, kind) -> None:
    """A profile roof's card (R3): its section, from its end — the glass
    slopes blue; the plain «Profile», its junctions as grips."""
    from . import roofprofile as RPF
    glass = QColor("#8fc3dd")
    bend = []
    if isinstance(kind, dict):           # one of his (roofuser.py)
        prof, rep = kind["prof"], int(kind.get("rep", 1))
        cov, bend = kind.get("pcov") or [], kind.get("pbend") or []
        kind = "mine"
    elif kind == "profile":
        prof, rep, cov = RPF.DEFAULT, 1, ["solid", "solid"]
    elif kind[2:] in RPF.CURVED:
        prof, rep, cov, bend = RPF.CURVED[kind[2:]]
    else:
        prof, rep, cov = RPF.PRESETS[kind[2:]]
    x0, x1, y0, top = 10.0, 86.0, 70.0, 24.0
    w = (x1 - x0) / rep
    p.setPen(_pen(INK, 6))
    p.drawLine(QPointF(x0 + 2, 86), QPointF(x0 + 2, y0))      # the walls
    p.drawLine(QPointF(x1 - 2, 86), QPointF(x1 - 2, y0))
    # the bay in metres as if 10 m wide (its arcs true), then on the card
    W = 10.0
    lines, zs = [], []
    for k in range(len(prof) - 1):
        a = (float(prof[k][0]) * W, float(prof[k][1]))
        c = (float(prof[k + 1][0]) * W, float(prof[k + 1][1]))
        kb = float(bend[k]) if k < len(bend) else 0.0
        q = [RPF.arc_point(a, c, kb, j / 12) for j in range(13)]             if abs(kb) > 1e-6 else [a, c]
        g = (cov[k] if k < len(cov) else "solid") != "solid"
        lines.append((q, g))
        zs += [z for _y, z in q]
    kz = (y0 - top) / max(max(zs), 1e-6)
    if rep == 1:          # one bay: never past 2.5 × its true height (a
        kz = min(kz, 2.5 * w / W)   # segmental arch is not a vault)
    for b in range(rep):
        for q, g in lines:
            p.setPen(_pen(glass if g else ACCENT, 5))
            for m in range(len(q) - 1):
                p.drawLine(QPointF(x0 + b * w + q[m][0] / W * w,
                                   y0 - q[m][1] * kz),
                           QPointF(x0 + b * w + q[m + 1][0] / W * w,
                                   y0 - q[m + 1][1] * kz))
        pts = [QPointF(x0 + b * w + float(f) * w, y0 - float(z) * kz)
               for f, z in prof]
        if kind == "profile":
            p.setPen(_pen(INK, 2))
            p.setBrush(QColor("#ffffff"))
            for q in pts:
                p.drawEllipse(q, 4, 4)
            p.setBrush(Qt.NoBrush)


def _guard(p, kind) -> None:
    """A low wall / guard seen from the front, on its floor."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(150)
    p.setPen(_pen(INK, 2.5))
    p.drawLine(QPointF(6, 86), QPointF(90, 86))        # the floor
    if kind == "wall":
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRect(QRectF(14, 30, 68, 56))
        p.setBrush(INK)
        p.drawRect(QRectF(10, 24, 76, 7))              # the coping
        return
    if kind == "boundary":
        # a tall wall between two piers, a gate in a gap
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRect(QRectF(6, 22, 40, 64))               # the wall
        p.setBrush(INK)
        for x in (4, 44, 82):                          # the piers
            p.drawRect(QRectF(x, 14, 10, 72))
        p.drawRect(QRectF(4, 19, 50, 4))                # its coping
        p.setPen(_pen(INK, 2.5))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(56, 26, 24, 57))              # the gate
        for x in (62, 68, 74):
            p.drawLine(QPointF(x, 28), QPointF(x, 81))
        return
    base = 86
    if kind == "wallrail":
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRect(QRectF(14, 60, 68, 26))
        base = 60
    p.setPen(_pen(INK, 4))
    p.drawLine(QPointF(12, 22), QPointF(84, 22))       # the top rail
    if kind == "glass":
        p.setPen(_pen(QColor("#3b4046"), 2))
        p.setBrush(glass)
        p.drawRect(QRectF(16, 26, 64, base - 30))
        p.setPen(Qt.NoPen)
        p.setBrush(INK)
        p.drawRect(QRectF(14, base - 6, 68, 6))         # the channel
        return
    p.setPen(_pen(INK, 3))
    for x in (16, 48, 80):
        p.drawLine(QPointF(x, 22), QPointF(x, base))
    p.setPen(_pen(ACCENT if kind == "steel" else INK, 2))
    for x in (24, 32, 40, 56, 64, 72):
        p.drawLine(QPointF(x, 26), QPointF(x, base - 4))


def _profile(p, key) -> None:
    """A profile's cut, the wall on its left, the floor or ceiling it sits
    on."""
    pts = PF.outline(key)
    d, h = PF.size(key)
    k = min(56 / max(d, 1e-3), 64 / max(h, 1e-3))
    x0 = 30
    a = PF.anchor_of(key)[0]
    y0 = 20 + h * k if a == "ceiling" else 80
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#4a4f56"))
    if PF.free_standing(key):                            # (no wall: centred)
        x0, y0 = 48 - d * k / 2, 48 + h * k / 2
    else:
        p.drawRect(QRectF(x0 - 14, 8, 14, 80))           # the wall
    if PF.free_standing(key):
        pass
    elif a == "floor":
        p.drawRect(QRectF(x0 - 14, 80, 74, 8))
    elif a == "ceiling":
        p.drawRect(QRectF(x0 - 14, 8, 74, 12))
    path = QPainterPath(QPointF(x0 + pts[0][0] * k, y0 - pts[0][1] * k))
    for u, v in pts[1:]:
        path.lineTo(x0 + u * k, y0 - v * k)
    path.closeSubpath()
    p.setBrush(QColor("#2f7df6"))
    p.setPen(_pen(INK, 2))
    p.drawPath(path)


def _column_order(p, sec, cbase, ccap) -> None:
    """A column from the front: its CAPITAL at the top of the card, its
    BASE at the foot, the shaft between them broken off — its middle left
    out, so both ends are drawn large enough to be told apart (his ask,
    23/11/2026: a whole column at a card's size was «a long rectangle,
    all alike»). Its section in the corner."""
    from . import column_orders as CO
    stub = 0.15                   # of the shaft, kept over the base / under
    hb = CO.height(CO.BASES.get(cbase), 1.0)     # the capital (its widths)
    half = CO.elevation(cbase, ccap, 2 * stub)
    top = max(z for _u, z in half)
    gap = 12.0                                   # px: the shaft left out
    wd = max(1.0 / 2 + max(u for u, _z in half), 0.5)
    k = min((84 - gap) / max(top, 1e-6), 42 / wd)
    r = k / 2                                    # half the shaft's width
    foot = 48 + (top * k + gap) / 2              # centred on the card
    yc = foot - (hb + stub) * k                  # where the shaft breaks

    def at(u, z, s):
        return QPointF(48 + s * (r + u * k), foot - z * k)
    path = QPainterPath(at(half[0][0], 0.0, 1))
    for u, z in half[1:]:
        path.lineTo(at(u, z, 1))
    for u, z in reversed(half):
        path.lineTo(at(u, z, -1))
    path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2f7df6"))
    for lift, clip in ((0.0, QRectF(0, yc, 96, 96)),           # the base
                       (gap, QRectF(0, yc - 96, 96, 96))):     # the capital
        p.save()
        p.translate(0, -lift)
        p.setClipRect(clip, Qt.IntersectClip)
        p.drawPath(path)
        p.restore()
    # the break: a short zig-zag across the shaft at both cut ends
    from PySide6.QtGui import QPolygonF
    p.setPen(_pen(INK, 1.6))
    z = min(3.0, r / 3)
    for y in (yc, yc - gap):
        p.drawPolyline(QPolygonF([
            QPointF(48 - r - 3, y), QPointF(48 - z, y),
            QPointF(48 - z / 2, y - 3), QPointF(48 + z / 2, y + 3),
            QPointF(48 + z, y), QPointF(48 + r + 3, y)]))
    p.setBrush(QColor("#4a4f56") if sec == "rect" else INK)
    if sec == "round":
        p.drawEllipse(QRectF(2, 2, 15, 15))
    else:
        p.setBrush(INK)
        p.drawRect(QRectF(3, 3, 13, 13))


def _copy(p, key) -> None:
    """An object copied along a path: three of it, side by side, on a line
    seen from the front — the middle one in the accent. A model of the
    catalog: its own picture (copy_img/, tools/copy_models_build.py)."""
    if key in PF.COPY_MODELS:
        import os
        pic = QPixmap(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "copy_img", key + ".png"))
        if not pic.isNull():
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF(4, 4, 88, 88), pic, QRectF(pic.rect()))
            return
    p.setPen(_pen(DIM, 2, dash=True))
    p.drawLine(QPointF(4, 84), QPointF(92, 84))         # the path
    if key == "hedge":                                  # one, running on
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#4f7f3f"))
        p.drawRoundedRect(QRectF(6, 50, 84, 34), 9, 9)
        p.setPen(_pen(QColor("#3c6531"), 1.5))
        for x in (34, 62):
            p.drawLine(QPointF(x, 54), QPointF(x, 82))
        return
    for i, x in enumerate((18, 48, 78)):
        ink = QColor("#2f7df6") if i == 1 else INK
        p.setPen(Qt.NoPen)
        p.setBrush(ink)
        if key == "bollard":
            p.drawRoundedRect(QRectF(x - 5, 52, 10, 32), 4, 4)
        elif key == "lamp":
            p.drawRect(QRectF(x - 2, 40, 4, 44))
            p.drawEllipse(QPointF(x, 36), 7, 7)
        elif key == "tree":
            p.setBrush(QColor("#9a6a3e"))
            p.drawRect(QRectF(x - 2, 60, 4, 24))
            p.setBrush(QColor("#5b9a4a") if i != 1 else ink)
            p.drawEllipse(QPointF(x, 46), 13, 17)
        elif key == "planter":
            p.drawRect(QRectF(x - 11, 66, 22, 18))
            p.setBrush(QColor("#5b9a4a"))
            p.drawEllipse(QPointF(x, 62), 9, 7)
        elif key == "post":
            p.drawRect(QRectF(x - 4, 40, 8, 44))
        elif key == "lit_bollard":
            p.drawRoundedRect(QRectF(x - 6, 54, 12, 30), 3, 3)
            p.setBrush(QColor("#f6e3a1"))
            p.drawRect(QRectF(x - 5, 58, 10, 6))
        elif key == "street_lamp":
            p.drawRect(QRectF(x - 6, 76, 12, 8))
            p.drawRect(QRectF(x - 1.5, 34, 3, 44))
            p.setBrush(QColor("#f6e3a1"))
            lant = QPainterPath()
            lant.moveTo(x - 3, 34)
            lant.lineTo(x - 6, 22)
            lant.lineTo(x + 6, 22)
            lant.lineTo(x + 3, 34)
            lant.closeSubpath()
            p.drawPath(lant)
            p.setBrush(ink)
            roof = QPainterPath()
            roof.moveTo(x - 8, 22)
            roof.lineTo(x, 13)
            roof.lineTo(x + 8, 22)
            roof.closeSubpath()
            p.drawPath(roof)
        elif key == "leafy_tree":
            p.setBrush(QColor("#9a6a3e"))
            p.drawRect(QRectF(x - 2, 58, 4, 26))
            p.setBrush(QColor("#5b9a4a") if i != 1 else ink)
            p.drawEllipse(QPointF(x - 6, 50), 8, 8)
            p.drawEllipse(QPointF(x + 6, 48), 8, 8)
            p.drawEllipse(QPointF(x, 38), 10, 10)
        elif key == "baluster":
            p.drawRect(QRectF(x - 6, 78, 12, 6))
            p.drawRect(QRectF(x - 6, 44, 12, 5))
            vase = QPainterPath()
            vase.moveTo(x - 3, 78)
            vase.cubicTo(x - 9, 72, x - 7, 62, x - 2, 54)
            vase.lineTo(x - 3, 49)
            vase.lineTo(x + 3, 49)
            vase.lineTo(x + 2, 54)
            vase.cubicTo(x + 7, 62, x + 9, 72, x + 3, 78)
            vase.closeSubpath()
            p.drawPath(vase)
        else:                                           # one of his own
            p.setPen(_pen(ink, 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(x - 9, 58, 18, 26))
            p.drawLine(QPointF(x - 9, 58), QPointF(x - 4, 52))
            p.drawLine(QPointF(x + 9, 58), QPointF(x + 14, 52))
            p.drawLine(QPointF(x - 4, 52), QPointF(x + 14, 52))
            p.drawLine(QPointF(x + 14, 52), QPointF(x + 14, 78))
            p.drawLine(QPointF(x + 14, 78), QPointF(x + 9, 84))


def _drape_flat(p) -> None:
    """A window between two curtains, from the front."""
    p.setPen(_pen(INK, 3))
    p.drawRect(26, 20, 44, 44)
    p.setPen(_pen(ACCENT, 3))
    for x in (14, 20, 26, 70, 76, 82):
        p.drawLine(x, 14, x, 82)
    p.setPen(_pen(INK, 4))
    p.drawLine(8, 12, 88, 12)


def _ceil_flat(p) -> None:
    """A stepped ceiling seen from below (cardiso draws the real one)."""
    p.setPen(_pen(INK, 3))
    p.drawRect(10, 10, 76, 76)
    p.setPen(_pen(ACCENT, 3))
    p.drawRect(24, 24, 48, 48)
    p.drawRect(36, 36, 24, 24)


def _street(p) -> None:
    """A street seen from above: its asphalt, a curb and a sidewalk each
    side, a corner turning round into a side street."""
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#3a3e45"))
    p.drawRect(QRectF(4, 34, 88, 28))                  # the road
    p.drawRect(QRectF(50, 62, 22, 30))                 # a side street
    p.setBrush(QColor("#b9b2a6"))
    p.drawRect(QRectF(4, 20, 88, 12))                  # the far sidewalk
    p.drawRect(QRectF(4, 64, 44, 12))                  # the near one
    p.drawRect(QRectF(74, 64, 18, 12))
    p.setPen(_pen(ACCENT, 2.5, dash=True))
    p.drawLine(QPointF(8, 48), QPointF(88, 48))         # the centre line


def _glaz(p, kind) -> None:
    """A glass grid seen from the front."""
    glass = QColor("#8fc3dd")
    glass.setAlpha(140)
    dim = kind in ("arched", "round")
    p.setPen(Qt.NoPen)
    p.setBrush(glass if not dim else QColor("#3a3f45"))
    if kind == "round":
        p.drawEllipse(QPointF(48, 48), 36, 36)
        p.setPen(_pen(DIM, 4))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(48, 48), 36, 36)
        return
    p.drawRect(QRectF(14, 12, 68, 74))
    ink = DIM if dim else INK
    p.setPen(_pen(ink, 5 if kind == "aluminium" else 3))
    p.setBrush(Qt.NoBrush)
    if kind == "arched":
        path = QPainterPath(QPointF(14, 86))
        path.lineTo(14, 46)
        path.arcTo(QRectF(14, 12, 68, 68), 180, -180)
        path.lineTo(82, 86)
        path.closeSubpath()
        p.drawPath(path)
        return
    p.drawRect(QRectF(14, 12, 68, 74))
    p.setPen(_pen(ACCENT, 2.5 if kind == "industrial" else 3.5))
    xs = {"industrial": (31, 48, 65), "aluminium": (48,),
          "partition": (37, 59)}[kind]
    for x in xs:
        p.drawLine(QPointF(x, 12), QPointF(x, 86))
    if kind != "partition":
        zs = (30.5, 49, 67.5) if kind == "industrial" else (49,)
        for z in zs:
            p.drawLine(QPointF(14, z), QPointF(82, z))


def _grid_open(p, kind) -> None:
    """An open grid (a cobogó, a lattice, slats) seen from the front: the
    bars on the wall behind, no glass."""
    wood = QColor("#9a6a3e")
    ink = wood if kind in ("lattice", "vslats") else INK
    p.setPen(Qt.NoPen)
    if kind == "bars":                 # the window behind them, its glass
        glass = QColor("#8fc3dd")
        glass.setAlpha(140)
        p.setBrush(glass)
    else:
        p.setBrush(QColor("#4a4f56"))
    p.drawRect(QRectF(14, 12, 68, 74))
    p.save()
    p.setClipRect(QRectF(14, 12, 68, 74))
    if kind == "bars":
        p.setPen(_pen(ink, 3))
        for k in range(1, 7):
            x = 14 + 68 * k / 7
            p.drawLine(QPointF(x, 12), QPointF(x, 86))
        p.setPen(Qt.NoPen)
        p.setBrush(ink)
        for z in (33, 61):
            p.drawRect(QRectF(14, z, 68, 5))
    elif kind == "square":
        p.setPen(_pen(ink, 2.5))
        for k in range(1, 5):
            x, z = 14 + 68 * k / 5, 12 + 74 * k / 5
            p.drawLine(QPointF(x, 12), QPointF(x, 86))
            p.drawLine(QPointF(14, z), QPointF(82, z))
    elif kind in ("diamond", "lattice"):
        dx, dz = (14, 7) if kind == "diamond" else (12, 12)
        p.setPen(_pen(ink, 2.5 if kind == "diamond" else 4.5))
        for k in range(-8, 10):
            x = 14 + k * dx
            run = 74 * dx / dz
            p.drawLine(QPointF(x, 12), QPointF(x + run, 86))
            p.drawLine(QPointF(x, 86), QPointF(x + run, 12))
    elif kind == "vslats":
        p.setPen(Qt.NoPen)
        p.setBrush(wood)
        for k in range(8):
            p.drawRect(QRectF(16 + k * 8.6, 12, 5, 74))
    elif kind == "hslats":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#b8bcc0"))
        for k in range(6):
            p.drawRect(QRectF(14, 15 + k * 12.4, 68, 6))
    p.restore()
    if kind != "vslats":
        p.setPen(_pen(ink, 4))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(14, 12, 68, 74))


PICS = {
    "grid_square": lambda p: _grid_open(p, "square"),
    "grid_diamond": lambda p: _grid_open(p, "diamond"),
    "grid_lattice": lambda p: _grid_open(p, "lattice"),
    "grid_vslats": lambda p: _grid_open(p, "vslats"),
    "grid_hslats": lambda p: _grid_open(p, "hslats"),
    "grid_bars": lambda p: _grid_open(p, "bars"),
    "glaz_industrial": lambda p: _glaz(p, "industrial"),
    "glaz_aluminium": lambda p: _glaz(p, "aluminium"),
    "glaz_partition": lambda p: _glaz(p, "partition"),
    "glaz_arched": lambda p: _glaz(p, "arched"),
    "glaz_round": lambda p: _glaz(p, "round"),
    "guard_wall": lambda p: _guard(p, "wall"),
    "guard_wallrail": lambda p: _guard(p, "wallrail"),
    "guard_glass": lambda p: _guard(p, "glass"),
    "guard_steel": lambda p: _guard(p, "steel"),
    "guard_boundary": lambda p: _guard(p, "boundary"),
    # (drawn in 3D by cardiso; here so the library knows them)
    **{"drape_" + k: _drape_flat for k in (
        "tool", "wave", "pinch", "box", "inverted", "pencil", "eyelet",
        "pocket", "tab", "sheer", "blackout", "double", "boxed", "tied",
        "cafe", "roller", "dual", "roman", "venetian", "alu", "honeycomb",
        "vertical", "panel", "shutters")},
    **{"ceil_" + k: _ceil_flat for k in ("tool", *CE.BY_KEY)},
    "street": _street,
    **{f"profile_{k}": (lambda p, k=k: _profile(p, k)) for k in PF.NATIVE},
    **({} if edition.lite() else {
        f"col_{k}": (lambda p, s=s, b=b, c=c: _column_order(p, s, b, c))
        for k, _l, s, b, c, _t in COLUMN_ORDERS}),
    **({} if edition.lite() else {
        f"col_{k}": (lambda p, what=what: _col_section(p, what))
        for k, _l, what, _t in COLUMN_SECTIONS}),
    **{f"copy_{k}": (lambda p, k=k: _copy(p, k))
       for k in (*PF.COPY_OBJECTS, PF.COPY_MINE)},
    "roof_gable": lambda p: _roof(p, "gable"),
    "roof_hip": lambda p: _roof(p, "hip"),
    "roof_flat": lambda p: _roof(p, "flat"),
    "roof_shed": lambda p: _roof(p, "shed"),
    "roof_hidden": lambda p: _roof(p, "hidden"),
    "roof_butterfly": lambda p: _roof(p, "butterfly"),
    "roof_mansard": lambda p: _roof(p, "mansard"),
    "roof_lt": lambda p: _roof(p, "lt"),
    **{"canopy_" + _c: (lambda p, c=_c: _canopy_pic(p, c))
       for _c in ("slab", "glass", "metal", "slats")},
    **{"roof_" + _k: (lambda p, k=_k: _roof(p, k))
       for _k in ("profile", "p_bays", "p_saw", "p_monitor", "p_bfly",
                  "p_vault", "p_segment", "p_csaw",
                  "t_cone", "t_bell", "t_dome", "t_oct")},
    "door_swing": _door_swing, "door_sliding": _door_sliding,
    "door_glass": _door_glass, "door_shop": _door_shop,
    "door_arched": _door_arched, "door_garage": _door_garage,
    "win_fixed": _win_fixed, "win_sliding": _win_sliding,
    "win_shop": _win_shop,
    "win_casement": _win_casement, "win_awning": _win_awning,
    "win_pivot": _win_pivot,
    "wall_15": lambda p: _wall(p, 15), "wall_20": lambda p: _wall(p, 20),
    "wall_10": lambda p: _wall(p, 10), "wall_curtain": _wall_curtain,
    **{"wall_look_" + _k: (lambda p, k=_k: _wall_look(p, k))
       for _k in ("render", "concrete", "brick", "block", "boards_v",
                  "boards_h", "glass_block")},
    "wall_grid_industrial": lambda p: _wall_grid(p, "industrial"),
    "wall_grid_full": lambda p: _wall_grid(p, "full"),
    "wall_grid_office": lambda p: _wall_grid(p, "office"),
    "wall_grid_storefront": lambda p: _wall_grid(p, "storefront"),
    "wall_grid_living": lambda p: _wall_grid(p, "living"),
    "wall_grid_partition": lambda p: _wall_grid(p, "partition"),
    "wall_grid_vent": lambda p: _wall_grid(p, "vent"),
    "wall_grid_jali": lambda p: _wall_grid(p, "jali"),
    "wall_grid_staggered": lambda p: _wall_grid_stagger(p, False),
    "wall_grid_staggered_panels": lambda p: _wall_grid_stagger(p, True),
    "col_rect": _col_rect, "col_round": _col_round,
    "beam_s": lambda p: _beam(p, 15, 40), "beam_m": lambda p: _beam(p, 20,
                                                                    45),
    "beam_l": lambda p: _beam(p, 20, 60),
    **({} if edition.lite() else {
        f"beam_{k}": (lambda p, sec=sec, w=w, h=h, tf=tf, tw=tw: _beam_sec(
            p, {"w": w, "h": h, "sec": sec, "tf": tf, "tw": tw}))
        for k, _l, sec, w, h, tf, tw, _t in BEAM_SECTIONS}),
    "slab_12": lambda p: _slab(p, 9), "slab_15": lambda p: _slab(p, 12),
    "slab_20": lambda p: _slab(p, 16),
    "slab_ceiling": lambda p: _ceiling(p),
    "slab_tiles": lambda p: _slab_layers(p, SLAB_TILES, "#e4e9ee"),
    "slab_timber": lambda p: _slab_layers(p, SLAB_TIMBER, "#a8743f"),
    "slab_roof": lambda p: _slab_layers(p, SLAB_ROOF, "#4f6d8a"),
    "slab_block": lambda p: _block(p),
    "stair_straight": _stair_straight, "stair_l": _stair_l,
    "stair_u": _stair_u,
    "ramp_straight": lambda p: _ramp(p, "straight"),
    "ramp_l": lambda p: _ramp(p, "L"), "ramp_u": lambda p: _ramp(p, "U"),
}


def _opening_pics() -> dict:
    """Every door's and window's card, from the front (cardpics.py) — what
    tells one from another at a glance (04/11/2026)."""
    from . import cardpics as CP
    W, D = CP.window, CP.door
    out = {
        "win_fixed": lambda p: W(p),
        "win_fixed_bars": lambda p: W(p, bars=(1, 1)),
        "win_industrial": lambda p: W(p, bars=(3, 3), dark=True),
        "win_sliding": lambda p: W(p, "sliding", 2),
        "win_sliding3": lambda p: W(p, "sliding", 3),
        "win_sliding4": lambda p: W(p, "sliding", 4),
        "win_slide_top": lambda p: W(p, "sliding", 3, top=True),
        "win_louvred3": lambda p: W(p, "sliding", 3, louvred=2),
        "win_louvred6": lambda p: W(p, "sliding", 6, louvred=4),
        "win_casement": lambda p: W(p, "casement", roles="LR"),
        "win_casement1": lambda p: W(p, "casement", roles="L",
                                     box=(26, 12, 70, 84)),
        "win_casement3": lambda p: W(p, "casement", roles="LFR"),
        "win_casement4": lambda p: W(p, "casement", roles="LRLR"),
        "win_fixed_hinged": lambda p: W(p, "casement", roles="FL",
                                        widths=(65, 35)),
        "win_wide_centre": lambda p: W(p, "casement", roles="LFR",
                                       widths=(25, 50, 25)),
        "win_casement_top": lambda p: W(p, "casement", roles="LR", top=True),
        "win_french_bars": lambda p: W(p, "casement", roles="LR", bars=(1, 2)),
        "win_sash": lambda p: W(p, "hung", box=(26, 8, 70, 88)),
        "win_sash_bars": lambda p: W(p, "hung", bars=(1, 1),
                                     box=(26, 8, 70, 88)),
        "win_awning": lambda p: W(p, "awning"),
        "win_pivot": lambda p: W(p, "pivot"),
        "win_round_arch": lambda p: CP.shaped(p, "round_arch"),
        "win_round_top": lambda p: CP.shaped(p, "round_top"),
        "win_seg_arch": lambda p: CP.shaped(p, "seg_arch"),
        "win_gothic": lambda p: CP.shaped(p, "pointed"),
        "win_gable": lambda p: CP.shaped(p, "pentagon"),
        "win_bulls_eye": lambda p: CP.shaped(p, "circle"),
        "win_oval": lambda p: CP.shaped(p, "oval"),
        "win_triangle": lambda p: CP.shaped(p, "triangle"),
        "win_trapezoid": lambda p: CP.shaped(p, "trapezoid"),
        "win_arch_casement": lambda p: CP.shaped(p, "round_arch", "casement"),
        # an empty Opening of each shape (László #117, 23/11/2026)
        **{f"void_{s}": (lambda p, s=s: CP.shaped(p, s, "void"))
           for s, _l in SHAPE_CHOICES},
        "door_swing": lambda p: D(p),
        "door_panelled": lambda p: D(p, "panels"),
        "door_six": lambda p: D(p, "six"),
        "door_half": lambda p: D(p, "half"),
        "door_french": lambda p: D(p, "glass"),
        "door_plank": lambda p: D(p, "planks"),
        "door_dutch": lambda p: D(p, "dutch"),
        "door_transom": lambda p: D(p, top=True),
        "door_double": lambda p: D(p, n=2),
        "door_double_panelled": lambda p: D(p, "panels", 2),
        "door_french2": lambda p: D(p, "glass", 2),
        "door_barn2": lambda p: D(p, "planks", 2),
        # (P3 D5: a pattern leaf)
        "door_gate": lambda p: D(p, "pattern", 2, wide=True),
        "door_jali": lambda p: D(p, "jali"),
        "door_screen": lambda p: D(p, "jali", op="sliding"),
        # (#31 A5: with sidelights)
        "door_side_right": lambda p: CP.door_sides(p, right=True),
        "door_side_left": lambda p: CP.door_sides(p, left=True,
                                                  glass="opaque"),
        "door_side_both": lambda p: CP.door_sides(p, True, True),
        "door_side_both_top": lambda p: CP.door_sides(p, True, True,
                                                      top=True),
        "door_side_planks": lambda p: CP.door_sides(p, left=True,
                                                    style="planks", panes=3),
        "door_side_panelled": lambda p: CP.door_sides(p, right=True,
                                                      style="panels",
                                                      glass="grey"),
        "door_side_double": lambda p: CP.door_sides(p, True, True, n=2),
        "door_sliding": lambda p: D(p, op="sliding"),
        "door_sliding2": lambda p: D(p, n=2, op="sliding"),
        "door_barn": lambda p: D(p, "planks", op="sliding"),
        "door_pocket": lambda p: CP.door_pocket(p),
        "door_arched": lambda p: CP.door_arched(p),
        "door_garage": lambda p: CP.garage(p, "sectional"),
        "door_rollup": lambda p: CP.garage(p, "rollup"),
        "door_tilt": lambda p: CP.garage(p, "tilt"),
    }
    return out


PICS.update(_opening_pics())
# a raised floor's cards (#32 — Pro; the shelf is the Pro's only)
PICS.update({f"raised_{k}": (lambda p, h=h: _raised(p, h))
             for k, h, _l, _t in RAISED_CARDS})
PICS["raised_more"] = lambda p: _raised(p, 0.6, dim=True)


def _pave_pic(p, key: str) -> None:
    """A paving's card: the ground it IS — its texture itself (IngeTrazo's
    library image, the one it wears in the Pro), a patch laid in the grass
    seen from above; no image: its colour (26/11/2026)."""
    c = _PV.card(key)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#4f7f3f"))                       # the grass round it
    p.drawRoundedRect(QRectF(2, 2, 92, 92), 10, 10)
    r = QRectF(12, 12, 72, 72)
    pic = None
    try:
        from . import materials as _M
        for cat in _M.library():
            for it in cat["items"]:
                if it["file"] == c["tex"]:
                    pic = QPixmap(it["path"])
                    break
            if pic is not None:
                break
    except Exception:  # noqa: BLE001 — its colour, then
        pic = None
    path = QPainterPath()
    path.addRoundedRect(r, 6, 6)
    p.save()
    p.setClipPath(path)
    if pic is not None and not pic.isNull():
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        side = min(pic.width(), pic.height())
        p.drawPixmap(r, pic, QRectF(0, 0, side, side))
    else:
        p.fillRect(r, QColor.fromRgbF(*c["color"]))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(QColor("#2b2f36"), 2))
    p.drawRoundedRect(r, 6, 6)
    if c.get("h", 0.0) > 0:                             # raised: its edge
        p.setPen(_pen(QColor("#2b2f36"), 5))
        p.drawLine(QPointF(15, 86), QPointF(84, 86))


for _c in _PV.CARDS:
    PICS["pave_" + _c["key"]] = (lambda p, k=_c["key"]: _pave_pic(p, k))
_cache: dict = {}


def picture(key: str) -> QIcon:
    if key not in _cache:
        pm = QPixmap(PX, PX)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        PICS.get(key, lambda _p: None)(p)
        p.end()
        _cache[key] = QIcon(pm)
    return _cache[key]


# ---- the panel -------------------------------------------------------------------------
from .look import ACCENT as UI_ACCENT, ACCENT_DARK  # noqa: E402 — the
# interface's picked / active follow IngeTrazo's accent (0.15.0, C3); the
# cards' pictures keep ArchXQ's orange
CARD_CSS = ("QToolButton { border: 1px solid #3a3f45; border-radius: 6px; "
            "padding: 4px; color: #d6d9dd; }"
            # the mouse over a card: as over «More» — the accent's line, a
            # touch of it in the back, the hand (his ask, 11/12/2026)
            f"QToolButton:hover {{ border: 1px solid {UI_ACCENT}; "
            f"background: {ACCENT_DARK}; }}"
            f"QToolButton:checked {{ border: 2px solid {UI_ACCENT}; "
            "color: #ffffff; }"
            "QToolButton:disabled { color: #6b7178; }")
#: a type in use that is not a favourite: dashed, at the strip's end
IN_USE_CSS = CARD_CSS.replace("border: 1px solid #3a3f45",
                              "border: 1px dashed #8a9099")
#: the small round buttons ON a card (the trash, the star)
PIN_CSS = ("QToolButton { border: none; border-radius: 9px; padding: 0; "
           "background: #2b2f34; color: #d6d9dd; font-size: 12px; }"
           "QToolButton:hover { background: #4a5058; color: #ffffff; }")
STAR_ON, STAR_OFF = "\u2605", "\u2606"         # ★ ☆
#: a row of chips wraps past this, so the panel keeps its width
CHIPS_WIDTH = 300
#: rows of cards before the strip scrolls on its own (with favourites.STRIP_MAX)
STRIP_ROWS = 5
#: the cards, WIDE (PLANO_ICONES.md etapa 1, his ask 10/12/2026): the
#: picture 3 : 2 (cardwide.py), the card lower — a row of three takes less
#: height; (card size, picture with one line of name, with two)
#: (92 wide: three of them and their gaps fit in CHIPS_WIDTH, the panel's
#: least — a name of 13 letters keeps one line)
STRIP_CARD, STRIP_PIC, STRIP_PIC2 = QSize(92, 80), QSize(80, 50), QSize(58, 34)
STRIP_CHARS = 13
ALL_CARD, ALL_PIC, ALL_PIC2 = QSize(104, 94), QSize(92, 60), QSize(66, 44)
#: the «More» card closing the strip (every type, in a window)
MORE_CSS = ("QToolButton { border: 1px dashed #6b7178; border-radius: 6px; "
            "padding: 4px; color: #d6d9dd; }"
            f"QToolButton:hover {{ border: 1px solid {UI_ACCENT}; "
            f"background: {ACCENT_DARK}; color: #ffffff; }}")
CHIP_CSS = ("QPushButton { border: 1px solid #3a3f45; border-radius: 4px; "
            "padding: 3px 10px; color: #d6d9dd; }"
            "QPushButton:hover { border-color: #6b7178; }"
            f"QPushButton:checked {{ border: 2px solid {UI_ACCENT}; "
            "color: #ffffff; }"
            "QPushButton:disabled { color: #6b7178; }")


SLIDER_CSS = ("QSlider::groove:horizontal { height: 8px; border-radius: 4px; "
              "background: #3a3f45; }"
              "QSlider::sub-page:horizontal { height: 8px; border-radius: 4px; "
              "background: #3d8fd6; }"
              "QSlider::handle:horizontal { width: 18px; height: 18px; "
              "margin: -5px 0; border-radius: 9px; background: #e8eaed; "
              "border: 2px solid #3d8fd6; }"
              "QSlider::handle:horizontal:hover { background: #ffffff; }")


#: an action button in the library (Sizes & levels…): the chips' look,
#: its border always orange (his ask, 2026-10-09)
ACTION_CSS = (f"QPushButton {{ border: 1px solid {UI_ACCENT}; "
              "border-radius: 4px; padding: 3px 14px; color: #d6d9dd; }"
              f"QPushButton:hover {{ background: {ACCENT_DARK}; "
              "color: #ffffff; }"
              f"QPushButton:pressed {{ background: {UI_ACCENT}; "
              "color: #ffffff; }")


def _two_lines(name: str, width: int = 11) -> str:
    """A card's name broken at the space nearest its middle when long."""
    if len(name) <= width or " " not in name:
        return name
    mid = len(name) / 2
    cut = min((i for i, ch in enumerate(name) if ch == " "),
              key=lambda i: abs(i - mid))
    return name[:cut] + "\n" + name[cut + 1:]


def layers_icon(layers, t: float | None = None, frame=None) -> QIcon:
    """A wall type's card: its layers across, outside at the bottom (as a
    plan with the building up) — the core brick-red, the finishes light; a
    light-framed core (``frame``, framing.py): its studs."""
    pm = QPixmap(PX, PX)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    _layers_pic(p, layers, t, frame)
    p.end()
    return QIcon(pm)


def _layers_pic(p: QPainter, layers, t: float | None = None,
                frame=None) -> None:
    """``layers_icon``'s drawing (a market card's picture too)."""
    from .look import paint_frame
    tot = sum(float(la["t"]) for la in layers) or float(t or 0.2)
    h = 26.0 + min(tot, 0.5) * 60.0              # thicker wall, taller band
    y = (PX + h) / 2
    for la in layers:                              # outside → inside, upward
        dh = h * float(la["t"]) / tot
        core = la.get("role") == "core"
        if core and frame:
            paint_frame(p, QRectF(12, y - dh, PX - 24, dh), frame,
                        float(la["t"]))
        else:
            p.fillRect(QRectF(12, y - dh, PX - 24, dh),
                       QColor("#b5654a") if core else QColor("#d9d4c7"))
        y -= dh
    p.setPen(_pen(INK, 2.0))
    p.drawRect(QRectF(12, (PX - h) / 2, PX - 24, h))


def _market_pic(p: QPainter, m) -> None:
    """A market card's picture: its layers (its «EXP» tag taken off, his
    call 2026-11-02)."""
    _layers_pic(p, m[3], None, m[4])


# the market cards' pictures: their layers (markets.py)
def _market_card(p: QPainter, m, what: str) -> None:
    """(its frame, its market and size seals, its layers: cardpics.py,
    04/11/2026 — the cards looked alike)"""
    from . import cardpics as CP
    CP.market(p, m, what)


for _m in MK.TYPES:
    PICS["mk_" + _m[0]] = (lambda p, m=_m: _market_card(p, m, "wall"))
for _m in MK.ROOFS:                       # the roofs' (2c)
    PICS["rk_" + _m[0]] = (lambda p, m=_m: _market_card(p, m, "roof"))
for _m in MK.FLOORS:                      # the floors' (4b): top on top
    PICS["fk_" + _m[0]] = (lambda p, m=_m: _market_card(p, m, "floor"))
PICS["rk_solid"] = (lambda p: _layers_pic(
    p, ({"name": "", "t": 0.20, "role": "core"},), None, None))


# ---- Tools ▸ Patterns (patterns.py — Pro, PLANO_PADROES.md 28/11/2026) ------
#: a card = a pattern (all of them generated, the families in «More»);
#: «None»: the solid wall back. How it goes in, its region, its sizes below
_PAT_ROT = tuple((float(a), f"{a}°") for a in (0, 15, 30, 45, 60, 90))


def _pattern_pic(p, pid: str) -> None:
    """A pattern's card: its own solid, three cells across, in the tools'
    blue (the material of the screen; the holes the card's ground)."""
    from PySide6.QtGui import QPainterPath
    from . import patterns as PT
    x0, y0, side = 10.0, 10.0, 76.0
    if pid == "none":
        p.setPen(_pen(INK, 2))
        p.setBrush(QColor("#4a4f56"))
        p.drawRect(QRectF(x0, y0, side, side))
        return
    pat = PT.get(pid)
    if pat is None:
        return
    try:
        g = PT.preview(pat, 1.0, 1.0, 3.0 if pat["module"] < 0.5 else 1.6)
    except Exception:  # noqa: BLE001 — a card never breaks the strip
        return
    path = QPainterPath()
    path.setFillRule(Qt.OddEvenFill)
    for q in getattr(g, "geoms", [g]):
        if q.is_empty or q.geom_type != "Polygon":
            continue
        for ring in [q.exterior] + list(q.interiors):
            pts = list(ring.coords)
            path.moveTo(x0 + pts[0][0] * side, y0 + (1 - pts[0][1]) * side)
            for u, v in pts[1:]:
                path.lineTo(x0 + u * side, y0 + (1 - v) * side)
            path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2f7df6"))
    p.drawPath(path)
    p.setPen(_pen(INK, 1.5))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(x0, y0, side, side))


def _pattern_shelf() -> Shelf:
    from . import patterns as PT
    fam = dict(PT.FAMILIES)
    # (a low wall's / a railing's / a void's pattern — patternels.py,
    # 29/11/2026: «_el» — pierces it whole: no «how», no «where»)
    wall = (lambda o: o.get("_el", "wall") == "wall"
            and not o.get("_draw"))
    draw = (lambda o: bool(o.get("_draw")))
    over = (lambda o: o.get("mode") == "over" and wall(o))
    pierce = (lambda o: o.get("mode", "pierce") == "pierce"
              and o.get("_el") not in ("void", "door"))
    # a «Pattern panel» (P3 D6): the tool's next one (no element picked)
    # or one selected — its thickness, and how it takes an IngeTrazo face
    tool = (lambda o: "_el" not in o and not o.get("_draw"))
    thick = (lambda o: over(o) or o.get("_el") == "panel" or tool(o))
    return Shelf("Patterns", (
        Type("none", "None", "pat_none", {"id": "none"},
             "No pattern: the solid wall back (Ctrl+Z does it too)"),) + tuple(
        Type(pt["id"], pt["name"], "pat_" + pt["id"], {"id": pt["id"]},
             fam.get(pt["family"], ""))
        for pt in PT.catalog() if pt["family"] != "mine"),
        (Part("mode", "How", (("pierce", "Pierce the wall"),
                              ("over", "Over the face")), wall,
              tip="Pierce: the pattern goes THROUGH the wall, its own "
                  "thickness — a cobogó wall, a jali. Over the face: the "
                  "wall stays whole, the pattern a screen in front of the "
                  "face clicked (a brise, a cladding) — on a slab, or on "
                  "a wall's top: a panel lying on it, that follows it"),
         Part("face", "IngeTrazo face", (("replace", "Replace the face"),
                                         ("keep", "Keep the face")), tool,
              tip="A click on a face of the model (a group of IngeTrazo, "
                  "standing, lying or sloped — a pergola's cover, a "
                  "gable): it becomes a panel with the pattern. Replace: "
                  "the panel in its place, the face gone (Ctrl+Z gives "
                  "it back). Keep: the face stays, the panel 1 mm in "
                  "front of it"),
         Part("region", "Where", (("all", "Whole wall"),
                                  ("height", "Between heights"),
                                  ("rect", "A stretch")), wall,
              tip="Whole wall: all of it. Between heights: from one height "
                  "to another over its floor. A stretch: from — to along "
                  "the wall (from its start) and between two heights"),
         _size("z0", "From height", 0.0, 20.0, 0.05, 0.90,
               (0.0, 0.30, 0.90, 1.10, 2.10),
               lambda o: o.get("region") in ("height", "rect") and wall(o),
               tip="Over the wall's foot"),
         _size("z1", "To height", 0.10, 20.0, 0.05, 2.60,
               (2.10, 2.40, 2.60, 2.80, 3.00),
               lambda o: o.get("region") in ("height", "rect") and wall(o)),
         _size("s0", "From (along)", 0.0, 100.0, 0.05, 0.0,
               (0.0, 0.50, 1.00),
               lambda o: o.get("region") == "rect" and wall(o),
               tip="From the wall's start (where it was drawn from)"),
         _size("s1", "To (along)", 0.10, 100.0, 0.05, 1.00,
               (1.00, 2.00, 3.00, 4.00),
               lambda o: o.get("region") == "rect" and wall(o)),
         # «Draw a screen» (29/11/2026): the next screen's own sizes
         _size("scr_h", "Screen height", 0.30, 20.0, 0.05, 2.10,
               (1.10, 2.10, 2.40, 2.70, 3.00), draw,
               tip="How high the next screen stands over the floor"),
         _size("scr_t", "Screen thickness", 0.02, 0.60, 0.01, 0.10,
               (0.05, 0.07, 0.10, 0.15, 0.20), draw,
               tip="Its thickness — a cobogó block's is 7 to 10 cm"),
         _size("frame", "Solid border", 0.0, 1.00, 0.01, 0.10,
               (0.0, 0.05, 0.10, 0.15, 0.20), pierce,
               tip="The wall kept solid all round the pattern — and round "
                   "its doors and windows (a low wall: its foot, its top "
                   "and a post at every bend)"),
         _size("module", "Module", 0.02, 3.00, 0.01, 0.20,
               (0.05, 0.10, 0.20, 0.30, 0.40, 0.60),
               tip="One cell of the pattern, across. None typed: its own "
                   "— a little bigger on a big wall, so it stays light"),
         # the same size as whole cells on the selected wall (29/11/2026:
         # as many across / up as you want; the module follows)
         _size("cols", "Cells across", 1, 400, 1, 10, (4, 6, 8, 12, 20),
               lambda o: o.get("cols") is not None, unit="",
               tip="How many whole cells across the wall's pattern — the "
                   "module follows"),
         _size("rows", "Cells up", 1, 400, 1, 6, (2, 4, 6, 8, 12),
               lambda o: o.get("rows") is not None, unit="",
               tip="How many whole cells up the wall's pattern — the "
                   "module follows"),
         _size("band", "Bar", 0.003, 0.30, 0.001, 0.02,
               (0.005, 0.01, 0.02, 0.03, 0.05),
               tip="The width of a bar — between two holes, the material "
                   "left between them"),
         Part("rot", "Turn", _PAT_ROT,
              tip="The pattern turned on the wall"),
         Part("fit", "Cells", ((True, "Whole cells"), (False, "Exact module")),
              tip="Whole cells: the module stretched a little so whole "
                  "cells fill the region (no cell cut at its edges). Exact "
                  "module: the module as typed, cut where it ends"),
         _size("gap", "Off the face", 0.0, 1.00, 0.01, 0.05,
               (0.0, 0.02, 0.05, 0.10, 0.20), over,
               tip="How far the screen stands off the wall's face"),
         _size("depth", "Depth", 0.005, 0.30, 0.005, 0.03,
               (0.01, 0.02, 0.03, 0.05, 0.10), thick,
               tip="The screen's own thickness — a panel's (on a face of "
                   "IngeTrazo, on a slab's top)"),
         Part("side", "Face", ((1, "Left of its line"),
                               (-1, "Right of its line")), over,
              tip="The face of the wall the screen stands on (a click on "
                  "a face picks it)"),
         Part("_type", "Wall type", (("save", "Save as wall type…"),), wall,
              dflt=lambda _o: None,
              tip="The selected wall — its layers and its pattern — one "
                  "of YOUR wall types: the next walls drawn of it are "
                  "born with this pattern"),
         Part("_cut", "For cutting", (("dxf", "Export DXF…"),),
              lambda o: wall(o) or o.get("_el") == "panel",
              dflt=lambda _o: None,
              tip="The selected walls' patterns, flat, in millimetres — "
                  "the outlines a laser, a CNC or a waterjet cuts")))


if not edition.lite():
    try:
        CATALOG["pattern"] = _pattern_shelf()
        PICS["pat_none"] = (lambda p: _pattern_pic(p, "none"))
        # (the slabs' «Pergola cover» — P3 D7: its slats)
        PICS["slab_pergola"] = (lambda p: _pattern_pic(p, "slats.vertical"))
        from . import patterns as _PT
        for _pt in _PT.catalog():
            PICS["pat_" + _pt["id"]] = (lambda p, k=_pt["id"]:
                                        _pattern_pic(p, k))
    except ImportError:              # (a Lite built without them)
        pass


#: his patterns' cards, drawn: (id, the pattern's object) → QIcon
_MINE_ICONS: dict = {}


def your_icon(key: str, t: dict) -> QIcon:
    """One of YOUR types' cards: a wall / slab type's layers, a profile's
    cut (never cached: it is his, edited at will). Layers of it hidden in
    the 3D (``_hidden``, layerview.py): a struck eye in its corner."""
    if key == "roof":                    # his roof profile (R3): its cut
        pm = QPixmap(PX, PX)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(PX / 96.0, PX / 96.0)
        try:
            _profile_pic(p, t)
        except Exception:  # noqa: BLE001 — a blank card, never a broken one
            pass
        p.end()
        return QIcon(pm)
    if key == "pattern":                 # his own pattern (P2): itself
        from . import patterns as PT
        if PT.get(t["id"]) is None:
            PT.add_user([t])
        pat = PT.get(t["id"])
        ck = (t["id"], id(pat))
        if ck in _MINE_ICONS:            # (drawn once: 60 ms a card)
            return _MINE_ICONS[ck]
        pm = QPixmap(PX, PX)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        try:
            _pattern_pic(p, t["id"])
        except Exception:  # noqa: BLE001 — a blank card, never a broken one
            pass
        p.end()
        if len(_MINE_ICONS) > 64:
            _MINE_ICONS.clear()
        _MINE_ICONS[ck] = QIcon(pm)
        return _MINE_ICONS[ck]
    if key != "profile":
        ic = layers_icon(t["layers"], t["t"], t.get("frame"))
        pat = (t.get("pattern") or {}).get("id")             if isinstance(t.get("pattern"), dict) else None
        if not t.get("_hidden") and not pat:
            return ic
        from . import icons
        pm = ic.pixmap(PX, PX)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        if pat:
            # a type WITH A PATTERN («Save as wall type», 29/11/2026): its
            # pattern's card small in the corner — its walls are born in it
            p.save()
            p.translate(PX - 44, PX - 44)
            p.scale(0.45, 0.45)
            p.fillRect(QRectF(6, 6, 84, 84), QColor("#1e2125"))
            try:
                _pattern_pic(p, pat)
            except Exception:  # noqa: BLE001 — the layers' card as ever
                pass
            p.restore()
        if t.get("_hidden"):
            p.setBrush(QColor(30, 33, 37, 220))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(PX - 38, 2, 36, 36))
            p.drawPixmap(PX - 35, 5, icons.icon("eye_off").pixmap(30, 30))
        p.end()
        return QIcon(pm)
    PF.add([t])
    pm = QPixmap(PX, PX)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    _profile(p, t["id"])
    p.end()
    return QIcon(pm)


def card_tip(t: Type) -> str:
    """A ready-made card's tooltip — a light-framed market type's says
    what it does not do yet."""
    from .i18n import tr
    tip = tr(t.tip or t.label)
    m = MK.get(t.key[2:]) if t.key.startswith("m_") else None
    if m is not None and m[4]:
        from .framebox import FRAME_TIP
        tip += "\n\n" + tr(FRAME_TIP)
    m = MK.roof(t.key[2:]) if t.key.startswith("r_") else None
    if m is not None and m[4]:
        from .framebox import ROOF_TIP
        tip += "\n\n" + tr(ROOF_TIP)
    return tip


#: the cards that always left the next one's sizes as they were
_KEEP_SIZES = frozenset({"swing", "sliding", "glass", "arched", "fixed",
                         "casement"})


def type_changes(t: Type, opts: dict, picked: int) -> dict:
    """What a ready-made card sets when clicked."""
    ch = dict(t.set)
    # the next one's sizes, nothing selected: a shopfront's — or a door's
    # again after a shopfront
    if t.init and not picked and (t.key == "shop"
                                  or opts.get("op") == "shop"):
        ch.update(t.init)
    # (a card is a whole model, 04/11/2026: nothing selected, the next one
    # comes with its usual sizes — a double door 1,60 m wide, a sash tall)
    elif t.init and not picked and t.key not in _KEEP_SIZES:
        ch.update(t.init)
    return ch


def _dup_mine(key: str, t, pick) -> list:
    """A pattern of ArchXQ's: «Duplicate as mine…» on its right-click (P2
    U3) — the same window as a drawing of his, this pattern read in it."""
    if key != "pattern" or t is None or t.key == "none"             or t.key.startswith("u_"):
        return []
    from .i18n import tr
    return [(tr("Duplicate as mine…"),
             lambda k=t.key: pick({"_types": "dupmine", "_tid": k}))]


def _mine_menu(key: str, tid: str, pick) -> list:
    """A pattern of HIS: its right-click (P2.1 D4) — Edit… · Rename… ·
    Duplicate · Export… (this one alone) · Delete, after its Help."""
    if key != "pattern":
        return []
    from .i18n import tr
    acts = (("edit", tr("Edit…")), ("rename", tr("Rename…")),
            ("duplicate", tr("Duplicate")), ("export_one", tr("Export…")),
            ("delete", tr("Delete…")))
    return [(None, None)] + [
        (text, lambda a=a: pick({"_types": a, "_tid": tid}))
        for a, text in acts]


def new_type_tip(key: str) -> str:
    from .i18n import tr
    if key == "profile":
        return tr("A profile of your own: draw its cut as a flat face with "
                  "IngeTrazo's tools, click here, then click the face")
    if key == "roof":
        return tr("The selected profile roof's section — its bays, "
                  "coverings, ends and arcs — kept in your library")
    if key == "pattern":
        return tr("A pattern of your own: draw a rectangle (the cell) and "
                  "the drawing inside it, select it all, click here")
    return (tr("A type of your own, from the wall selected (or the next "
               "one's thickness) — then its layers in the wall's window, "
               "«Layers»") if key == "wall" else
            tr("A type of your own, from the slab selected (or the next "
               "one's thickness) — then its layers in the slab's window, "
               "«Layers»"))


class Card(QToolButton):
    """A type's card. On the strip, the mouse over it shows a small TRASH
    in its corner (off the favourites — 0.17.0); in the window a STAR is
    always there (on / off the favourites)."""

    def __init__(self, size: QSize, css: str = CARD_CSS) -> None:
        super().__init__()
        self.setStyleSheet(css)
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setFixedSize(size)
        self.setCursor(Qt.PointingHandCursor)   # (as «More»: 11/12/2026)
        self.pin = None
        self.hover_only = False
        self.on_double = None            # (YOUR type's card: its window)
        #: its right-click (cardhelp.attach, 20/11/2026): fn() → [(text,
        #: fn)] — Help first
        self.on_menu = None

    def contextMenuEvent(self, e) -> None:  # noqa: N802
        if self.on_menu is None:
            super().contextMenuEvent(e)
            return
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        for text, fn in self.on_menu():
            if text is None:                 # (None, None): a separator
                m.addSeparator()
                continue
            m.addAction(text).triggered.connect(lambda _c=False, fn=fn: fn())
        e.accept()
        m.exec(e.globalPos())

    def mouseDoubleClickEvent(self, e) -> None:  # noqa: N802
        if self.on_double is not None and e.button() == Qt.LeftButton:
            self.on_double()
            return
        super().mouseDoubleClickEvent(e)

    def add_pin(self, text: str, tip: str, on_click, hover_only: bool):
        b = _Pin(self)
        b.setStyleSheet(PIN_CSS)
        b.setText(text)
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedSize(QSize(18, 18))
        b.move(self.width() - 21, 3)
        b.clicked.connect(lambda _c=False: on_click())
        b.setVisible(not hover_only)
        self.pin, self.hover_only = b, hover_only
        return b

    def enterEvent(self, e) -> None:
        if self.pin is not None and self.hover_only:
            self.pin.show()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:
        # the mouse onto the trash «leaves» the card too (Qt): it stays
        self.hide_pin()
        super().leaveEvent(e)

    def hide_pin(self) -> None:
        from PySide6.QtGui import QCursor
        if self.pin is not None and self.hover_only and not self.rect(
                ).contains(self.mapFromGlobal(QCursor.pos())):
            self.pin.hide()


class _Pin(QToolButton):
    """The trash / star on a card: leaving it off the card hides it."""

    def leaveEvent(self, e) -> None:
        card = self.parent()
        if isinstance(card, Card):
            card.hide_pin()
        super().leaveEvent(e)


def trash_icon() -> QIcon:
    """A small bin, light ink (the trash on a favourite's card)."""
    pm = QPixmap(QSize(28, 28))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(_pen(INK, 2.4))
    p.drawLine(QPointF(6, 8), QPointF(22, 8))
    p.drawLine(QPointF(11, 8), QPointF(12, 5))
    p.drawLine(QPointF(12, 5), QPointF(16, 5))
    p.drawLine(QPointF(16, 5), QPointF(17, 8))
    path = QPainterPath()
    path.moveTo(8, 9)
    path.lineTo(9.5, 23)
    path.lineTo(18.5, 23)
    path.lineTo(20, 9)
    p.drawPath(path)
    p.drawLine(QPointF(12, 12), QPointF(12.4, 20))
    p.drawLine(QPointF(16, 12), QPointF(15.6, 20))
    p.end()
    return QIcon(pm)


def more_icon() -> QIcon:
    """A big plus in a ring, light ink (the «More» card)."""
    pm = QPixmap(QSize(40, 40))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(_pen(INK, 2.4))
    p.drawEllipse(QPointF(20, 20), 16, 16)
    p.setPen(_pen(INK, 3.2))
    p.drawLine(QPointF(20, 11), QPointF(20, 29))
    p.drawLine(QPointF(11, 20), QPointF(29, 20))
    p.end()
    return QIcon(pm)


class Swatches(QWidget):
    """The fabrics as round colours, six to a row — the name in the tip;
    ``on_pick(key)``. For the strip and the window alike."""

    def __init__(self, choices, value, on_pick=None, parent=None) -> None:
        super().__init__(parent)
        from .i18n import tr
        from .interior import COLORS, SLATS
        paint = {**SLATS, **COLORS}
        self.value, self.on_pick = value, on_pick
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(5)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for i, (v, text) in enumerate(choices):
            c = QColor.fromRgbF(*paint[v]).name()
            b = QToolButton()
            b.setCheckable(True)
            b.setChecked(v == value)
            b.setFixedSize(28, 28)
            b.setToolTip(tr(text))
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                f"QToolButton {{ background: {c}; border: 1px solid #4a5058;"
                " border-radius: 14px; } QToolButton:hover { border: 2px "
                "solid #e6e6e6; } QToolButton:checked { border: 3px solid "
                f"{UI_ACCENT}; }}")
            b.clicked.connect(lambda _c=False, v=v: self._picked(v))
            group.addButton(b)
            grid.addWidget(b, i // 6, i % 6)
        grid.setColumnStretch(6, 1)

    def _picked(self, v) -> None:
        self.value = v
        if self.on_pick is not None:
            self.on_pick(v)


def _wipe(layout) -> None:
    while layout.count():
        it = layout.takeAt(0)
        if it.widget() is not None:
            it.widget().deleteLater()
        elif it.layout() is not None:
            _wipe(it.layout())


class NoWheelSlider(QSlider):
    """A bar the mouse wheel never moves — the wheel scrolls the strip (his
    test, 2026-10-11: scrolling over the library changed sizes unseen)."""

    def wheelEvent(self, e) -> None:
        e.ignore()


class LibraryPanel(QWidget):
    """The library of one element: type cards, part chips. ``on_pick(key,
    changes)`` gets what was clicked; ``show(key, opts, pro_locked,
    picked)`` (re)fills it — None hides it."""

    def __init__(self, on_pick, on_live=None, fit=None) -> None:
        super().__init__()
        self.on_pick = on_pick
        self.on_live = on_live        # a slider dragged: (key, changes)
        #: fit(key, option, value) → the value the selected ones can take
        #: (a door never wider than its wall's room) — the bar stops there
        self.fit = fit
        #: dyn(key, opts) → more Parts, made for the SELECTION (a door's
        #: «Along the wall», over its own wall; a stair's «Move») — ui's
        self.dyn = None
        #: your_types(key) → YOUR wall / slab types [{"id", "name",
        #: "layers", "t"}] (0.15.0): cards of their own under the
        #: ready-made ones — ui's
        self.your_types = None
        self.key = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 8)
        lay.setSpacing(6)
        self.head = QLabel()
        f = self.head.font()
        f.setBold(True)
        self.head.setFont(f)
        top = QHBoxLayout()
        top.addWidget(self.head)
        top.addStretch(1)
        # (every type, in a window: the «More» card closing the strip —
        # beside the title it went unseen, his note 2026-11-02)
        from .help import help_button
        top.addWidget(help_button("library"))
        #: the last show_for's arguments (a star / a trash shows it again)
        self._args = None
        self._favs, self._new, self._yours, self._ready = [], [], [], []
        self._saved = None
        lay.addLayout(top)
        self.sub = QLabel()
        self.sub.setWordWrap(True)
        self.sub.setStyleSheet("color: #8a9099;")
        lay.addWidget(self.sub)
        # one selected: «Select all windows on this level (14)» — the batch
        # edit found without a right-click (L1, Kamen #68, 2026-10-31)
        self.more = QPushButton()
        self.more.setCursor(Qt.PointingHandCursor)
        self.more.setStyleSheet(
            "QPushButton { text-align: left; color: #8fb8f9; background: "
            "transparent; border: none; padding: 0px; }"
            "QPushButton:hover { color: #2f7df6; text-decoration: "
            "underline; }")
        self._more_fn = None
        self.more.clicked.connect(
            lambda _c=False: self._more_fn and self._more_fn())
        self.more.hide()
        lay.addWidget(self.more)
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 0, 0)
        self.body_lay.setSpacing(6)
        lay.addWidget(self.body)
        # a Building element's PREVIEW under its cards (its side drawing,
        # what it will be, «Sizes & levels…»): made anew only when what it
        # shows changes
        self.fields = QWidget()
        self.fields_lay = QVBoxLayout(self.fields)
        self.fields_lay.setContentsMargins(0, 6, 0, 0)
        lay.addWidget(self.fields)
        # given the whole strip (a Building element's), the room left over
        # goes under it — never between its parts (his screen, 2026-10-09)
        lay.addStretch(1)
        self.fields_ident = None
        self.fields.hide()
        self.hide()

    def set_fields(self, make, ident) -> None:
        """``make()`` → the fields' widget, made only when ``ident`` (what
        they edit) changes; ``make`` None: no fields."""
        if make is None:
            ident = None
        if ident == self.fields_ident and (ident is None or
                                           self.fields_lay.count()):
            self.fields.setVisible(ident is not None)
            return
        while self.fields_lay.count():
            w = self.fields_lay.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.fields_ident = ident
        if make is not None:
            self.fields_lay.addWidget(make())
        self.fields.setVisible(make is not None)

    def _clear(self) -> None:
        _wipe(self.body_lay)

    def _icon_chips(self, part: Part, opts: dict):
        """A window's shapes as pictures, five to a row — the name in the
        tip (nine chips of words would not fit the strip)."""
        grid = QGridLayout()
        grid.setSpacing(4)
        value = opts.get(part.key) or UNSET.get(part.key)
        group = QButtonGroup(self)
        group.setExclusive(True)
        if value is None and part.dflt is not None:
            value = part.dflt(opts)
        for i, (v, text) in enumerate(part.choices):
            on = _same(v, value)
            b = QToolButton()
            if part.icons:
                from . import icons as _IC
                b.setIcon(_IC.icon(part.icons[i]))
            else:
                b.setIcon(shape_icon(v, 30, on))
            b.setIconSize(QSize(30, 30))
            b.setCheckable(True)
            b.setChecked(on)
            b.setToolTip(text)
            b.setStyleSheet(CHIP_CSS.replace("QPushButton", "QToolButton")
                            .replace("padding: 3px 10px", "padding: 2px"))
            if part.icons:
                b.clicked.connect(lambda _c=False, k=part.key, v=v:
                                  self.on_pick(self.key, {k: v}))
            else:
                b.clicked.connect(lambda _c=False, v=v:
                                  self.on_pick(self.key,
                                               shape_changes(v, opts)))
            group.addButton(b)
            grid.addWidget(b, i // 5, i % 5)
        grid.setColumnStretch(5, 1)
        return grid

    def _slider(self, part: Part, opts: dict):
        """0 … 100 %: dragged, the model follows live (``on_live``); let
        go (or a click / a key), it is kept (``on_pick``: one Ctrl+Z)."""
        row = QHBoxLayout()
        s = NoWheelSlider(Qt.Horizontal)
        # well in view (his eye, 2026-10-08: the host's thin one hardly
        # showed): a thick track, the open part in blue, a round handle
        s.setStyleSheet(SLIDER_CSS)
        s.setMinimumHeight(24)
        s.setRange(0, 100)
        s.setValue(int(round(float(opts.get(part.key, 0.0) or 0.0) * 100)))
        s.setToolTip("Drag: the selected ones open and close as you go")
        val = QLabel(f"{s.value()} %")
        val.setFixedWidth(42)
        val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(s, 1)
        row.addWidget(val)

        def moved(v) -> None:
            val.setText(f"{v} %")
            if s.isSliderDown():
                if self.on_live is not None:
                    self.on_live(self.key, {part.key: v / 100.0})
            else:                                  # a click / a key: kept
                self.on_pick(self.key, {part.key: v / 100.0})
        s.valueChanged.connect(moved)
        s.sliderReleased.connect(
            lambda: self.on_pick(self.key, {part.key: s.value() / 100.0}))
        return row

    def _size_bar(self, part: Part, opts: dict):
        """A measure: the bar, dragged, pulls to the usual sizes (Shift:
        cm by cm) and the model follows live; its field shows it and takes
        a typed one (Enter). Let go / Enter: kept, one Ctrl+Z. Double
        click on the bar: its default."""
        from PySide6.QtWidgets import QApplication, QLineEdit, QSlider
        lo, hi, step, default = part.size
        K = 1000                          # the bar counts in thousandths
        pct = part.unit in ("%", "°")     # not a length: a slope, an angle
        # how near a usual size pulls — never more than 2 % of the bar's
        # span (a glass's place, 0…10 cm, was pulled to 1 / 2.5 cm wherever
        # it was dragged — his test, 2026-10-15: «as if held back»)
        lo_, hi_ = part.size[0], part.size[1]
        tol = 0.4 if pct else min(0.025, max(part.size[2],
                                             (hi_ - lo_) * 0.02))

        # a length in a feet-inch / mm document: shown in its unit, the bar
        # on whole inches (1/4", 1/16" for the fine ones), the usual sizes
        # rounded to the inch (his ask, 2026-10-16 — American viewers)
        from . import compat
        from .look import imperial_step
        host = part.unit == "m" and compat.doc_length_unit() != "m"
        inch = compat.imperial()
        if host and inch:
            step = imperial_step(step)
        snaps = tuple(round(q / 0.0254) * 0.0254 for q in part.snaps) \
            if host and inch else part.snaps
        if host and inch and (self.key, part.key) in IMPERIAL_SNAPS:
            snaps = tuple(i * 0.0254
                          for i in IMPERIAL_SNAPS[(self.key, part.key)])
        if host and inch and snaps:            # a double click: the nearest
            default = min(snaps, key=lambda q: abs(q - default))

        def text(v):
            if host:
                return compat.fmt_len(v)
            return f"{v:.1f}" if pct else f"{v:.3f}".rstrip("0").rstrip(".") \
                if step < 0.01 else f"{v:.2f}"

        sh = part.shift

        def changes(v):
            return dict(part.also, **{part.key: round(v - sh, 4)})

        # a TYPED measure goes past the bar's end (his ask, 2026-10-18: a
        # ramp's 6 m landing could not reach the façade) — the bar is the
        # usual sizes; the field, what you mean (a slope / angle: not past)
        typed_hi = hi if pct else hi * 4
        # …and a move's bar (−1…1, «Move across»): «−2» goes 2 m back, as
        # «3» goes 3 m on (audit 20/11/2026, #6 — the low end was not
        # widened). A size's low end stays: a 0.4 m door bar starting at
        # 0.50 still takes 0.50 (cut in silence, his rule of 19/11).
        typed_lo = lo * 4 if lo < 0 and not pct else lo

        def fitted(v, typed=False):
            v = min(max(v, typed_lo if typed else lo),
                    typed_hi if typed else hi)
            if self.fit is not None:
                v = self.fit(self.key, part.key, v - sh) + sh
            return v

        class Bar(NoWheelSlider):
            def mouseDoubleClickEvent(self, _e):
                keep(default)

        row = QHBoxLayout()
        s = Bar(Qt.Horizontal)
        s.setStyleSheet(SLIDER_CSS)
        s.setMinimumHeight(24)
        s.setRange(int(round(lo * K)), int(round(hi * K)))
        s.setSingleStep(int(round(step * K)))
        s.setPageStep(int(round(step * K)) * 2)
        try:
            now = float(opts[part.key]) + sh
        except (KeyError, TypeError, ValueError):
            now = default
        s.setValue(int(round(now * K)))
        s.setToolTip(part.tip or "Drag: the selected ones follow — it pulls "
                     "to the usual sizes; Shift = "
                     + ("1/4 inch" if host and inch else "centimetre")
                     + " by " + ("1/4 inch" if host and inch else "centimetre")
                     + ". Double click: " + text(default)
                     + ("" if host else f" {part.unit}"))
        f = QLineEdit(text(now))
        f.setFixedWidth(84 if host else 54)
        f.setAlignment(Qt.AlignRight)
        f.setToolTip("Type an exact one + Enter (3'7\" · 43\" · 110 cm)"
                     if host and inch else
                     "Type an exact one + Enter (0.85 · 85 cm · 850 mm"
                     if not pct else "Type an exact one + Enter")
        f.setStyleSheet("QLineEdit { background: #1d2025; border: 1px solid "
                        "#3a3f45; border-radius: 3px; padding: 1px 4px; "
                        "color: #e6e6e6; } QLineEdit:focus { border-color: "
                        f"{UI_ACCENT}; }}")
        u = QLabel("" if host else part.unit)
        u.setStyleSheet("color: #8a9099;")
        row.addWidget(s, 1)
        row.addWidget(f)
        row.addWidget(u)
        quiet = [False]

        def put(v):
            quiet[0] = True
            try:
                s.setValue(int(round(v * K)))
            finally:
                quiet[0] = False
            f.setText(text(v))

        def snapped(raw):
            if QApplication.keyboardModifiers() & Qt.ShiftModifier:
                fine = 0.1 if pct else 0.00635 if host and inch else 0.01
                return round(raw / fine) * fine
            near = min(snaps, key=lambda q: abs(q - raw), default=None)
            if near is not None and abs(near - raw) <= tol:
                return near
            if host and inch:                  # on a whole inch, not from lo
                return round(raw / step) * step
            return lo + round((raw - lo) / step) * step

        def keep(v, typed=False):
            v = fitted(v, typed)
            put(v)
            self.on_pick(self.key, changes(v))

        def moved(iv):
            if quiet[0]:
                return
            v = fitted(snapped(iv / K))
            put(v)
            if s.isSliderDown():
                if self.on_live is not None:
                    self.on_live(self.key, changes(v))
            else:                              # a click on the track / a key
                self.on_pick(self.key, changes(v))
        s.valueChanged.connect(moved)
        s.sliderReleased.connect(lambda: keep(s.value() / K))

        def typed():
            v = parse_measure(f.text(), part.unit, typed_hi)
            if v is None:
                f.setText(text(s.value() / K))
                return
            keep(v, typed=True)
        f.returnPressed.connect(typed)
        return row

    def _mine_click(self, opt: str, tid: str) -> None:
        """A pattern of HIS clicked: picked — or, the same card clicked
        again within the double-click time (on this card or on the one the
        strip was made again with), its editor."""
        import time
        from PySide6.QtWidgets import QApplication
        now = time.monotonic()
        last = getattr(self, "_mine_last", None)
        self._mine_last = (tid, now)
        if last is not None and last[0] == tid \
                and now - last[1] < QApplication.doubleClickInterval() / 1000:
            self._mine_edit(tid)
            return
        self.on_pick(self.key, {opt: tid})

    def _mine_edit(self, tid: str) -> None:
        """A pattern of HIS: its editor (a double-click, two clicks)."""
        self._mine_last = None
        self.on_pick(self.key, {"_types": "edit", "_tid": tid})

    def _your_types(self, opts: dict, pro_locked: bool) -> None:
        """YOUR wall / slab types (0.15.0, A2; slabs: slab layers): a card
        each (its layers drawn) and «+ New type» — picked: the next ones
        take it, the selected ones become it; its layers' bars below edit it
        for every element of it."""
        from .i18n import tr
        opt = TYPE_OPT[self.key]
        try:
            items = list(self.your_types(self.key) or ())
        except Exception:  # noqa: BLE001 — no cards, the rest stays
            items = []
        from .help import help_button
        lab = QLabel(tr("My patterns") if self.key == "pattern"
                     else tr("Your types"))
        lab.setStyleSheet("color: #8a9099; font-size: 11px; "
                          "letter-spacing: 1px;")
        # the title and its «?»: how to make one (his ask, 10/11/2026 — the
        # «+ New from a face» link said nothing of the how)
        head = QHBoxLayout()
        head.setSpacing(6)
        head.addWidget(lab)
        head.addWidget(help_button("yours_" + self.key))
        head.addStretch(1)
        self.body_lay.addLayout(head)
        grid = QGridLayout()
        grid.setSpacing(6)
        cur = opts.get(opt) or ""
        # ALL of them, no favourites: his own, made and deleted at will (his
        # call, 2026-10-28 — «in use» + its star never let him delete one);
        # the trash DELETES the type (asked first; its walls keep the layers)
        prof = self.key in ("profile", "roof")   # (kept in his library)
        mine = self.key == "pattern"
        for i, t in enumerate(items):
            b = self._card(STRIP_CARD, CARD_CSS)
            from . import cardstyle as CS        # (blueprint, purple)
            b.setIcon(CS.card_of(your_icon(self.key, t),
                                 ("yours", self.key, repr(t))))
            # a long name on two lines (his screen: «Exteri… teste»)
            text = _two_lines(t["name"], STRIP_CHARS)
            b.setIconSize(STRIP_PIC2 if "\n" in text else STRIP_PIC)
            b.setText(text)
            b.setCheckable(True)
            b.setChecked(t["id"] == cur)
            b.setToolTip(t["name"] + ("  (ArchXQ IT Pro)" if pro_locked
                                      else "") + "\n"
                         + (tr("Double-click: its name")
                            if self.key == "roof"
                            else tr("Double-click: its name and category")
                            if prof
                            else tr("Double-click: edit it — its walls "
                                    "follow") if mine
                            else tr("Double-click: its name and layers"))
                         + ("\n" + tr("In this project only — picked, "
                                      "«+ Add to my library» below")
                            if t.get("project_only") else "")
                         + ("\n" + tr("Some of its layers are hidden in the "
                                      "3D — «Show all layers» in its window")
                            if t.get("_hidden") else ""))
            if mine:
                # a pattern of his: two clicks on its card open its editor
                # even when the strip was made again between them (a
                # pattern picked in the view: the 1st click puts it in and
                # the strip comes back new — the 2nd fell on another card,
                # no double-click; his test, 01/12/2026)
                b.clicked.connect(lambda _c=False, tid=t["id"]:
                                  self._mine_click(opt, tid))
                b.on_double = lambda tid=t["id"]: self._mine_edit(tid)
            else:
                b.clicked.connect(lambda _c=False, tid=t["id"]: self.on_pick(
                    self.key, {opt: tid}))
                b.on_double = lambda tid=t["id"]: self.on_pick(
                    self.key, {"_types": "edit", "_tid": tid})
            from . import cardhelp as CH          # its right-click: Help
            CH.attach(b, self.key, mine=t, extra=_mine_menu(
                self.key, t["id"], lambda ch, k=self.key: self.on_pick(k, ch)))
            p = b.add_pin("", tr("Delete this profile from your library — "
                                 "the ones placed stay") if prof else
                          tr("Delete this pattern from your library — the "
                             "walls with it keep it") if mine else
                          tr("Delete this type — its elements keep its "
                             "layers"),
                          lambda tid=t["id"]: self.on_pick(
                              self.key, {"_types": "delete", "_tid": tid}),
                          True)
            p.setIcon(trash_icon())
            p.setIconSize(QSize(14, 14))
            grid.addWidget(b, i // 3, i % 3)
        # the last card: «Add» — the «More» card's look (the ring with +, the
        # dashed border: «here is more», one sign everywhere — his call,
        # 10/11/2026), in place of the «+ New from a face» link
        a = self._card(STRIP_CARD, MORE_CSS)
        a.setIcon(more_icon())
        a.setIconSize(QSize(34, 34))
        a.setText(tr("Add"))
        a.setToolTip(new_type_tip(self.key))
        a.setCursor(Qt.PointingHandCursor)
        a.clicked.connect(lambda _c=False: self.on_pick(
            self.key, {"_newtype": True}))
        grid.addWidget(a, len(items) // 3, len(items) % 3)
        self.add_card = a
        # three even columns, as the strip above — with one or two cards
        # the row spread out of line with it
        for c in range(3):
            grid.setColumnStretch(c, 1)
            grid.setColumnMinimumWidth(c, STRIP_CARD.width())
        self.body_lay.addLayout(grid)
        # the types' own actions (A4): the one marked edited (its window:
        # name + layers) or duplicated — deleted: its card's trash; every
        # type to a file and back — another project, another PC
        row = QHBoxLayout()
        row.setSpacing(2)
        acts = []
        if cur and any(t["id"] == cur for t in items):
            acts += [("edit", tr("Edit…"))] + (
                [] if prof else [("duplicate", tr("Duplicate"))])
        if mine and any(t["id"] == cur and t.get("project_only")
                        for t in items):
            acts += [("keep", tr("+ Add to my library"))]
        if not prof:                     # (a profile: kept in his library)
            acts += [("import", tr("Import…"))]
            if items:
                acts += [("export", tr("Export…"))]
        for act, text in acts:
            b = QPushButton(text)
            b.setFlat(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("QPushButton { color: #5bc8e8; border: none; "
                            "padding: 1px 4px; } QPushButton:hover { "
                            "text-decoration: underline; }")
            # a pattern's Edit… / Duplicate / + Add: the card MARKED — a
            # pattern picked in the view (or its wall) marks ITS card, not
            # the tool's next one (his test, 01/12/2026: Edit… did nothing,
            # the tool's next was «None»)
            ch = {"_types": act}
            if mine and act in ("edit", "duplicate", "keep") and cur:
                ch["_tid"] = cur
            b.clicked.connect(lambda _c=False, ch=ch: self.on_pick(
                self.key, dict(ch)))
            row.addWidget(b)
        if acts:
            row.addStretch(1)
            self.body_lay.addLayout(row)

    # ---- favourites (0.17.0) ----------------------------------------------------
    def _fav_state(self, shelf: Shelf) -> None:
        """The element's favourites, read: ``_favs``, ``_new``, ``_yours``."""
        self._yours = []
        if self.key in TYPE_OPT and self.your_types is not None:
            try:
                self._yours = list(self.your_types(self.key) or ())
            except Exception:  # noqa: BLE001 — no types of his, the rest
                self._yours = []
        self._ready = [(t.key, t.set is None) for t in shelf.types]
        self._saved = FV.load(self.key)
        # (YOUR types are never favourites — always shown, 2026-10-28)
        self._favs, self._new = FV.resolve(self._saved, self._ready, [])
        if self._saved is None:          # (windows, doors: the main 8)
            self._favs = FV.first_strip(self.key, self._favs)

    def _keep(self, favs, seen: bool = False) -> None:
        d = FV.kept(favs, self._ready, [], self._saved, seen)
        FV.save(self.key, d)
        self._saved = d

    def set_favourite(self, fkey: str, on: bool) -> None:
        favs = list(self._favs)
        if (fkey in favs) != on:
            favs = FV.toggle(favs, fkey)
        self._keep(favs)
        self.refresh()

    def refresh(self) -> None:
        if self._args is not None:
            self.show_for(*self._args)

    def _stair_code(self, opts: dict) -> None:
        """The stair's code check, one line (stairrules.py) — for a storey
        of the new-floor height (Settings): the window has the whole check,
        with its own levels."""
        try:
            from . import compat, prefs
            from . import stairrules as SR
            from . import stairs as ST
            from .i18n import tr
            r = dict(ST.DEFAULT, **{k: v for k, v in opts.items()
                                    if k in ST.DEFAULT})
            hh = float(prefs.get("floor_height"))
            s = ST.steps(r, 0.0, hh)
            key = SR.current()
            ok, text = SR.summary(SR.check(r, s, key, fmt_cm=compat.fmt_cm,
                                           fmt_len=compat.fmt_len), key)
        except Exception:  # noqa: BLE001 — the shelf without its line
            return
        mark = "✓" if ok else "!"
        lab = QLabel(f"{mark}  {text}  ·  "
                     + tr("for a {h} storey — the window checks it all",
                          h=compat.fmt_len(hh)))
        lab.setWordWrap(True)
        lab.setStyleSheet("color: %s; font-size: 11px;"
                          % ("#7fbf7f" if ok else "#f0b44c"))
        lab.setToolTip(tr("A guide, never a rule: check the stair with your "
                          "engineer and your local code"))
        self.body_lay.addWidget(lab)

    def _card(self, size: QSize, css: str) -> Card:
        return Card(size, css)

    def _pin(self, b: Card, fkey: str, in_use: bool) -> None:
        """A card's corner: a star on the «in use» one (pin it), a trash
        on a favourite (off the strip — never the last one)."""
        from .i18n import tr
        if in_use:
            b.add_pin(STAR_OFF, tr("Keep it on this strip (favourites)"),
                      lambda: self.set_favourite(fkey, True), False)
        elif FV.can_drop(self._favs):
            t = b.add_pin("", tr("Off this strip — nothing is deleted; "
                                 "«More» brings it back"),
                          lambda: self._drop(fkey), True)
            t.setIcon(trash_icon())
            t.setIconSize(QSize(14, 14))

    def _drop(self, fkey: str) -> None:
        from PySide6.QtGui import QCursor

        from .i18n import tr
        self.set_favourite(fkey, False)
        QToolTip.showText(QCursor.pos(), tr("Off the favourites — the star "
                                            "in «More» brings it back"))

    def open_all(self) -> None:
        if self._args is None:
            return
        key, opts, pro_locked, picked = self._args
        self._keep(self._favs, seen=True)      # the «new» dot goes
        self.refresh()
        AllTypesDialog(self, key, opts, picked, pro_locked).exec()

    def set_more(self, text: str | None, fn=None) -> None:
        """The link under the hint («Select all … (14)»); None: none."""
        self._more_fn = fn
        if text:
            self.more.setText(text)
        self.more.setVisible(bool(text))

    def show_for(self, key, opts: dict | None, pro_locked: bool = False,
                 picked: int = 0) -> None:
        shelf = CATALOG.get(key)
        if shelf is None or opts is None:
            self.key = None
            self.hide()
            return
        self.key = key
        self._args = (key, opts, pro_locked, picked)
        self._clear()
        from .i18n import tr
        self._fav_state(shelf)
        n = sum(1 for t in shelf.types if t.set is not None) + len(
            self._yours)
        self.head.setText(tr("Library") + " · " + tr(shelf.title)
                          + ("   PRO" if pro_locked else ""))
        apart = key in BUILDING_ELEMENTS
        self.sub.setText(
            # (#32: the raised floor's cards change the PROJECT, never the
            # footings selected)
            tr("How high the ground floor stands over the ground — the "
               "foundation walls go down to it by themselves")
            if key == "footing" else
            tr("Click a type to change the {what} selected — or "
               "double-click one: its window changes them all", what=picked)
            if picked > 1 else
            tr("Click a type to change the {what} selected", what=picked)
            if picked else
            tr("Pick a tool — its models come on this strip")
            if key == "interior" else
            tr("Pick a model, then click the window — it finds its place by "
               "itself")
            if key == "drapery" else
            tr("Pick a model, then click inside a room — it fills it, wall "
               "to wall, and follows the walls")
            if key == "fceiling" else
            tr("Pick a type, then click where it starts — sizes and levels: "
               "the button below")
            if apart else
            tr("Pick a type, then draw — the sizes are in the options bar on "
               "top, or drag them below")
            if any(pt.kind == "size" for pt in shelf.parts) else
            tr("Pick a type, then draw — the sizes are in the options bar on "
               "top"))
        grid = QGridLayout()
        grid.setSpacing(6)
        cur = current_type(shelf, opts)
        # the FAVOURITES only (0.17.0); the type in use that is not one:
        # dashed, at the end («soon» ones: in the window only)
        favs, use = FV.strip([k for k in self._favs
                              if not k.startswith("u:")], cur)
        by = {t.key: t for t in shelf.types if t.set is not None}
        cards = [by[k] for k in favs if k in by] + (
            [by[use]] if use in by else [])
        # a long strip scrolls on its own, so the shape, the colours and the
        # sizes stay in sight; «More» then comes first, never down below
        rolled = len(cards) + 1 > STRIP_ROWS * 3
        first = 1 if rolled else 0
        for i, t in enumerate(cards, first):
            in_use = t.key == use
            b = self._card(STRIP_CARD, IN_USE_CSS if in_use else CARD_CSS)
            from . import cardstyle as CS        # (blueprint: etapa 2)
            b.setIcon(CS.card_picture(t.pic, tab=self.key))
            # (smaller with two lines: they fit under it; a long name is
            # broken at a space, never cut in the middle — 04/11/2026)
            text = (t.label + "\n" + tr("in use") if in_use
                    else _two_lines(tr(t.label), STRIP_CHARS))
            # (lower with two lines: a «g» on the second line is not cut at
            # the card's foot)
            b.setIconSize(STRIP_PIC2 if "\n" in text else STRIP_PIC)
            b.setText(text.replace("&", "&&"))
            b.setCheckable(True)
            b.setChecked(t.key == cur)
            b.setToolTip(card_tip(t)
                         + ("  (ArchXQ IT Pro)" if pro_locked else ""))
            from . import cardhelp as CH          # its right-click: Help
            CH.attach(b, self.key, t, extra=_dup_mine(
                self.key, t, lambda ch: self.on_pick(self.key, ch)))
            ch = type_changes(t, opts, picked)
            b.clicked.connect(lambda _c=False, ch=ch:
                              self.on_pick(self.key, ch))
            if key != "interior":            # (tools: no star, no trash)
                self._pin(b, t.key, in_use)
            grid.addWidget(b, i // 3, i % 3)
        # the last card: EVERY type, in a window (favourites — 0.17.0). A
        # card as big as the types', where the eye already is: the small
        # «★ All N…» beside the title went unseen (his note, 2026-11-02)
        m = self._card(STRIP_CARD, MORE_CSS)
        m.setIcon(more_icon())
        m.setIconSize(QSize(34, 34))
        m.setText(tr("More") + ("  •" if self._new else ""))
        m.setToolTip(tr("Every type ({n}) — the star puts one on this strip",
                        n=n) + ("  ·  " + tr("New types")
                                if self._new else ""))
        m.setCursor(Qt.PointingHandCursor)
        m.clicked.connect(lambda _c=False: self.open_all())
        at = 0 if rolled else len(cards)
        if key == "interior":                # every tool is there already
            m.deleteLater()
            for c in range(3):
                grid.setColumnStretch(c, 1)
                grid.setColumnMinimumWidth(c, STRIP_CARD.width())
        else:
            grid.addWidget(m, at // 3, at % 3)
        self.more_card = m if key != "interior" else None
        if rolled:
            holder = QWidget()
            holder.setLayout(grid)
            grid.setContentsMargins(0, 0, 0, 0)
            box = QScrollArea()
            box.setWidgetResizable(True)
            box.setFrameShape(QFrame.NoFrame)
            box.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            box.setWidget(holder)
            # (a row cut in half says there is more)
            box.setFixedHeight(int((STRIP_ROWS - 0.5) * 92))
            self.body_lay.addWidget(box)
        else:
            self.body_lay.addLayout(grid)
        if key in TYPE_OPT and self.your_types is not None:
            self._your_types(opts, pro_locked)
        more = ()
        if self.dyn is not None:
            try:
                more = tuple(self.dyn(key, opts) or ())
            except Exception:  # noqa: BLE001 — no extra bars, the rest stays
                more = ()
        for part in shelf.parts + more:
            if part.window:                  # (its window's alone)
                continue
            if part.show is not None and not part.show(opts):
                continue
            lab = QLabel(part.label)
            if key == "glazing":         # («Columns»: of panes, not pillars)
                lab.setProperty("axq_ctx", "grid")
            lab.setStyleSheet("color: #8a9099;")
            self.body_lay.addWidget(lab)
            if part.kind == "slider":
                self.body_lay.addLayout(self._slider(part, opts))
                continue
            if part.kind == "size":
                self.body_lay.addLayout(self._size_bar(part, opts))
                continue
            if part.kind == "icons":
                self.body_lay.addLayout(self._icon_chips(part, opts))
                continue
            if part.kind == "swatch":
                self.body_lay.addWidget(Swatches(
                    part.choices, opts.get(part.key),
                    lambda v, k=part.key: self.on_pick(self.key, {k: v})))
                continue
            row = QHBoxLayout()
            row.setSpacing(4)
            used = 0                    # a long row wraps (7 leaf styles)
            group = QButtonGroup(self)
            group.setExclusive(True)
            value = opts.get(part.key)
            if value is None:
                value = part.dflt(opts) if part.dflt else part.choices[0][0]
            for ch in part.choices:
                v, text = ch[0], ch[1]
                soon = len(ch) > 2 and ch[2] == "soon"
                pro = len(ch) > 2 and ch[2] == "pro" and edition.lite()
                c = QPushButton(text + (" · soon" if soon else
                                        " · Pro" if pro else ""))
                c.setStyleSheet(CHIP_CSS)
                c.setCheckable(True)
                c.setChecked(_same(v, value))
                c.setEnabled(not soon and not pro)
                if pro:
                    c.setToolTip("In ArchXQ IT Pro")
                elif soon:
                    c.setToolTip("Coming soon — the library keeps growing")
                else:
                    c.clicked.connect(lambda _c=False, k=part.key, v=v:
                                      self.on_pick(self.key, {k: v}))
                group.addButton(c)
                c.ensurePolished()
                cw = c.sizeHint().width() + 4
                if used and used + cw > CHIPS_WIDTH:
                    row.addStretch(1)
                    self.body_lay.addLayout(row)
                    row = QHBoxLayout()
                    row.setSpacing(4)
                    used = 0
                used += cw
                row.addWidget(c)
            row.addStretch(1)
            self.body_lay.addLayout(row)
        if key == "stair":
            self._stair_code(opts)
        # the greyed ones, said plainly (his ask, 2026-10-08: not everyone
        # reads «soon» on a grey card)
        if any(len(c) > 2 and c[2] == "soon" for pt in shelf.parts
               for c in pt.choices):
            note = QLabel("Greyed items are on the way — they switch on "
                          "with the coming updates.")
            note.setWordWrap(True)
            note.setStyleSheet("color: #6b7178; font-size: 11px;")
            self.body_lay.addWidget(note)
        self.show()


class AllTypesDialog(QDialog):
    """«★ All N…» — every type of the element (0.17.0): searched by name,
    by category; a STAR on each card puts it on the strip or takes it off
    (at once — the strip behind follows); a click on a card picks it (the
    next one drawn, or the ones selected become it) and closes, WITHOUT
    making it a favourite. «soon» ones live here, greyed."""

    def __init__(self, panel: LibraryPanel, key: str, opts: dict,
                 picked: int, pro_locked: bool) -> None:
        from .i18n import tr
        super().__init__(panel.window())
        self.panel, self.key, self.opts = panel, key, opts
        self.picked, self.pro_locked = picked, pro_locked
        self.shelf = CATALOG[key]
        self.cat = None
        self.setWindowTitle(tr("Library") + " · " + tr(self.shelf.title))
        self.setModal(True)
        # (a big library: wider, and more cards to a row)
        self.columns = 6 if len(self.shelf.types) > 30 else 4
        self.resize(780 if self.columns > 4 else 560,
                    680 if self.columns > 4 else 560)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.count = QLabel()
        top.addWidget(self.count)
        top.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search…"))
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(200)
        self.search.textChanged.connect(lambda _t: self.fill())
        top.addWidget(self.search)
        lay.addLayout(top)
        self.chips = QVBoxLayout()
        self.chips.setSpacing(4)
        lay.addLayout(self.chips)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.inner = QWidget()
        self.inner_lay = QVBoxLayout(self.inner)
        self.inner_lay.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(self.inner)
        lay.addWidget(scroll, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close = QPushButton(tr("Close"))
        close.setStyleSheet(CHIP_CSS)
        close.clicked.connect(self.reject)
        bottom.addWidget(close)
        lay.addLayout(bottom)
        self._chips()
        self.fill()

    # ---- what is shown -------------------------------------------------------------
    def _keys(self) -> list:
        return [t.key for t in self.shelf.types] + [
            FV.ukey(t["id"]) for t in self.panel._yours]

    def _cats(self) -> list:
        return FV.categories(self.key, self._keys(),
                             self.key in TYPE_OPT
                             and self.panel.your_types is not None)

    def _chips(self) -> None:
        from .i18n import tr
        cats = self._cats()
        if len(cats) < 2:
            return
        group = QButtonGroup(self)
        row = None
        for i, name in enumerate([None] + [n for n, _k in cats]):
            if i % 8 == 0:                   # (many categories: two rows)
                if row is not None:
                    row.addStretch(1)
                row = QHBoxLayout()
                row.setSpacing(4)
                self.chips.addLayout(row)
            # («&» shown as itself, not a shortcut: «Shop & garage»)
            c = QPushButton((tr(name) if name else tr("All"))
                            .replace("&", "&&"))
            c.setStyleSheet(CHIP_CSS)
            c.setCheckable(True)
            c.setChecked(name is None)
            c.clicked.connect(lambda _c=False, n=name: self._pick_cat(n))
            group.addButton(c)
            row.addWidget(c)
        row.addStretch(1)

    def _pick_cat(self, name) -> None:
        self.cat = name
        self.fill()

    def fill(self) -> None:
        from .i18n import tr
        lay = self.inner_lay
        _wipe(lay)
        favs = list(self.panel._favs)
        nf = len(favs)
        self.count.setText(tr("Favourites {n} / {m}", n=nf, m=FV.STRIP_MAX)
                           + ("  —  " + tr("the strip will scroll")
                              if nf > FV.STRIP_MAX else ""))
        self.count.setStyleSheet(
            f"color: {UI_ACCENT if nf > FV.STRIP_MAX else '#8a9099'};")
        q = self.search.text().strip().lower()
        by = {t.key: t for t in self.shelf.types}
        yours = {FV.ukey(t["id"]): t for t in self.panel._yours}
        cur = current_type(self.shelf, self.opts)
        opt = TYPE_OPT.get(self.key)
        cur_u = FV.ukey(self.opts.get(opt)) if opt and self.opts.get(opt) \
            else None
        for name, keys in self._cats():
            if self.cat is not None and name != self.cat:
                continue
            items = []
            for k in keys:
                label = yours[k]["name"] if k in yours else by[k].label
                if q and q not in label.lower() and q not in tr(
                        label).lower():
                    continue
                items.append(k)
            new_card = name == FV.YOURS and not q
            if not items and not new_card:
                continue
            if name:
                h = QLabel(tr(name))
                h.setStyleSheet("color: #8a9099; font-size: 11px; "
                                "letter-spacing: 1px;")
                if new_card:                 # «yours»: its «?» — how to add
                    from .help import help_button
                    hr = QHBoxLayout()
                    hr.setSpacing(6)
                    hr.addWidget(h)
                    hr.addWidget(help_button("yours_" + self.key))
                    hr.addStretch(1)
                    lay.addLayout(hr)
                else:
                    lay.addWidget(h)
            grid = QGridLayout()
            grid.setSpacing(6)
            cards = [self._card(k, by.get(k), yours.get(k),
                                k in (cur, cur_u), k in favs) for k in items]
            if new_card:
                cards.append(self._new_card())
            for i, b in enumerate(cards):
                grid.addWidget(b, i // self.columns, i % self.columns)
            grid.setColumnStretch(self.columns, 1)
            lay.addLayout(grid)
        lay.addStretch(1)

    def _card(self, k, t, mine, on: bool, fav: bool) -> Card:
        from .i18n import tr
        b = Card(ALL_CARD)
        from . import cardstyle as CS
        if mine is not None:
            b.setIcon(CS.card_of(your_icon(self.key, mine),
                                 ("yours", self.key, repr(mine))))
            text = _two_lines(mine["name"], 13)
            b.setIconSize(ALL_PIC2 if "\n" in text else ALL_PIC)
            b.setText(text)
            ch = {TYPE_OPT[self.key]: mine["id"]}
        else:
            b.setIcon(CS.card_picture(t.pic, tab=self.key))
            soon = t.set is None
            text = (t.label + "\nsoon" if soon
                    else _two_lines(tr(t.label), 14))
            b.setIconSize(ALL_PIC2 if "\n" in text else ALL_PIC)
            b.setText(text.replace("&", "&&"))
            if soon:
                b.setEnabled(False)
                b.setToolTip(tr("Coming soon — the library keeps growing"))
                return b
            b.setToolTip(card_tip(t))
            ch = type_changes(t, self.opts, self.picked)
        from . import cardhelp as CH              # its right-click: Help
        CH.attach(b, self.key, t, mine, extra=_dup_mine(
            self.key, t, self._pick) if mine is None else None)
        b.setCheckable(True)
        b.setChecked(on)
        b.clicked.connect(lambda _c=False, ch=ch: self._pick(ch))
        if mine is not None:                 # his own: no star (2026-10-28)
            return b
        b.add_pin(STAR_ON if fav else STAR_OFF,
                  tr("Off this strip") if fav else
                  tr("Keep it on this strip (favourites)"),
                  lambda k=k, fav=fav: self._star(k, not fav), False)
        if fav:
            b.pin.setStyleSheet(PIN_CSS + f"QToolButton {{ color: "
                                          f"{UI_ACCENT}; }}")
            if not FV.can_drop(self.panel._favs):
                b.pin.setEnabled(False)       # the last one stays
        return b

    def _new_card(self) -> Card:
        from .i18n import tr
        # the strip's «Add» card, larger (the «More» look: one sign)
        b = Card(ALL_CARD, MORE_CSS)
        b.setIcon(more_icon())
        b.setIconSize(QSize(40, 40))
        b.setText(tr("Add"))
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(new_type_tip(self.key))
        b.clicked.connect(lambda _c=False: self._pick({"_newtype": True}))
        return b

    def _star(self, k: str, on: bool) -> None:
        self.panel.set_favourite(k, on)
        self.fill()

    def _pick(self, ch: dict) -> None:
        self.accept()
        self.panel.on_pick(self.key, ch)
