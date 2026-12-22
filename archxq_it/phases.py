# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""ArchXQ phase model — pure data, no Qt.

The workflow is a path of phases shown all at once on top — a guide, not
a lock: every phase is always open, each one's ✔ is its own progress.
Structure and Walls swap places with the structural system (frame vs
load-bearing walls).

Each phase offers ELEMENTS (its submenu). Picking an element shows its
drawing METHODS on the left and its PROPERTIES on the right.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Prop:
    name: str
    kind: str                     # len | int | angle | choice | text | check
    default: object = None
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class Method:
    label: str
    icon: str | None = None       # icons.icon() key (host's or ArchXQ's)


@dataclass(frozen=True)
class Element:
    key: str
    label: str                    # the submenu says WHAT (a verb when drawn)
    methods: tuple[Method, ...]   # the left strip says HOW
    props: tuple[Prop, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Phase:
    key: str
    label: str
    hint: str
    elements: tuple[str, ...]


def _e(key, label, methods, *props) -> Element:
    """methods: "Label" or ("Label", "icon_key")."""
    ms = tuple(Method(*m) if isinstance(m, tuple) else Method(m)
               for m in methods)
    return Element(key, label, ms, tuple(props))


L, I, A, C, T, K = "len", "int", "angle", "choice", "text", "check"
MATERIALS = ("Concrete", "Brick", "Block", "Wood", "Steel")

ELEMENTS: dict[str, Element] = {e.key: e for e in (
    # -- Project
    # (edited in the Project dialog — the panel shows a summary)
    _e("project_settings", "Edit project", ("Edit project…",)),
    # (the Project button's menu only — his call, 07/11/2026: a first-time
    # user looks for it there; with a project already, a new tab)
    _e("new_project", "New project", ("New project…",)),
    _e("levels", "Levels", ("Add floor above", "Add basement",
                            "Edit levels…")),
    # -- Terrain: the submenu says what, the left strip how
    _e("plot", "Draw plot", (("Rectangle", "rectangle"),
                             ("Rectangle from centre", "rectangle_center"),
                             ("Rotated rectangle", "rotated_rect"),
                             ("Point by point", "geopath")),
       # («From survey points» comes back once it is made: a survey mixes
       # boundary and inner points — which ones close the plot is his call)
       # (no «Ground level» field here: a prototype's that nothing read —
       # audit 20/11/2026, #10; the project's own is in «Edit project»)
       ),
    _e("plot_edit", "Edit plot", (("Move points", "move"),
                                  ("Add point", "add_point"),
                                  ("Delete point", "eraser"),
                                  ("Sides & heights…", "comp_nivel"),
                                  ("Fold line", "line"),
                                  ("Delete plot", "eraser"))),
    # (no «Snap to» choice either — nothing read it, #10: the grid's snap
    # is the plan's own switch, the survey points always pull)
    # the ground as measured: points inside the plot (a file, or clicked)
    _e("survey", "Survey points", (("Add point", "add_point"),
                                   ("Delete point", "eraser"),
                                   ("Points & import…", "survey"))),
    _e("setbacks", "Setbacks", (("Mark front sides", "offset"),),
       Prop("Front", L, 5.0), Prop("Back", L, 3.0), Prop("Sides", L, 1.5)),
    # (the bottom is chosen in the options bar, before drawing)
    _e("excavation", "Excavation", (("Rectangle", "rectangle"),
                                    ("Rectangle from centre",
                                     "rectangle_center"),
                                    ("Rotated rectangle", "rotated_rect"),
                                    ("Point by point", "geopath"),
                                    ("Circle", "circle"),
                                    ("Ramp", "ramp"))),
    # (the top — a height, a level, an elevation — in the options bar)
    _e("fill", "Fill / Platform", (("Rectangle", "rectangle"),
                                   ("Rectangle from centre",
                                    "rectangle_center"),
                                   ("Rotated rectangle", "rotated_rect"),
                                   ("Point by point", "geopath"),
                                   ("Circle", "circle"))),
    _e("excavation_edit", "Edit excavation / fill", (("Move points", "move"),
                                              ("Add point", "add_point"),
                                              ("Delete point", "eraser"),
                                              ("Delete excavation",
                                               "eraser"))),
    _e("ground", "Ground", (),
       Prop("Thickness", L, 0.5)),
    # -- Structure
    # -- Structure: how and how big — all in the options bar, as the walls
    _e("column", "Column", ()),
    _e("beam", "Beam", ()),
    _e("slab", "Slab", ()),
    # a drawn slab's corners and sides with the mouse (slabedit.py, his ask
    # 2026-10-12)
    _e("slab_edit", "Edit slabs", (("Move points", "move"),
                                   ("Move side", "move"),
                                   ("Add point", "add_point"),
                                   ("Delete point", "eraser"),
                                   # its corners rounded, its sides bent
                                   # (PLANO_CURVAS F1, promised 13/11/2026)
                                   ("Round corner", "round_corner"),
                                   ("Bend side", "bend_side"),
                                   # an opening cut out of a slab, from
                                   # where its outline is edited too (his
                                   # ask, 2026-11-11)
                                   ("Cut opening", "slab_hole"))),
    _e("footing", "Footing", ()),
    # -- Walls
    # HOW it is drawn (rectangle, point by point, arc, circle…), its
    # alignment, thickness and height: all in the options bar (ArchiCAD's
    # Info Box) — the left strip has nothing to repeat. A partition is a
    # thinner wall; walls join by themselves.
    _e("wall", "Wall", (),
       Prop("Material", C, "Brick", MATERIALS)),
    # a straight wall's ends with the mouse — the walls ending at the same
    # corner follow (a customer's ask, 2026-10-05)
    _e("wall_edit", "Edit walls", (("Move points", "move"),
                                   # (0.15.0, B1: a wall cut in two at a
                                   # click; a wall's end on to another's line)
                                   ("Split", "wall_split"),
                                   # (its inverse: two walls in line made
                                   # one — C2a, idea #11.2, 12/11/2026)
                                   ("Join", "wall_join"),
                                   ("Trim / Extend", "wall_trim"),
                                   # (as Revit's: reference, then the edge)
                                   ("Align", "align"))),
    _e("wall_import", "Walls from DXF", ()),
    # an image or a PDF page lying on the level, to draw over (refs.py —
    # his ask, 18/11/2026); its actions are the options bar's icons
    _e("reference", "Image / PDF reference", ()),
    # a line between two rooms with no wall (an open living room and
    # kitchen) — nothing in 3D, dashed in the plan (separators.py, D5)
    _e("separator", "Room separator", (("Draw", "geopath"),
                                       ("Delete", "eraser"))),
    # -- Openings
    # -- Openings: placed on a wall; sizes in the options bar
    _e("door", "Door", ()),
    _e("window", "Window", ()),
    _e("void", "Opening", ()),
    # -- Roof: one element; its type (gable, hip, flat + parapet), slope,
    # overhang… in the options bar, as the walls
    _e("roof", "Roof", ()),
    # -- Documentation
    # -- Documentation: made on the host's own sheets (the «+» by «Model»)
    # — options in the bar; the sheets are edited in the host's composer
    # (the studio: the documentation's own window — PLANO_DOCUMENTACAO_
    # PLANTAS.md; the bar is only its door: mobility, his call 2026-10-22)
    _e("studio", "Open the studio", ()),
    _e("update_all", "Update all sheets", ()),
    _e("rooms", "Rooms", ()),
    _e("sheets", "Drawings & sheets", ()),
    _e("section", "Section line", ()),
    _e("export", "Export (PDF / DXF)", ()),
    # -- Tools (the top bar's «Tools ▾», apart from the phases): procedures
    # that make things along a path (PLANO_TOOLS_CAMINHO.md, 2026-10-29)
    _e("along", "Along a path", (("Profile along", "geopath"),
                                 ("Copy along", "geopath"))),
    # -- Tools ▸ Patterns (PLANO_PADROES.md, 28/11/2026): a card, then a
    # click on a wall's face — it gains the pattern
    _e("patterns", "Patterns", (("Apply a pattern", "pattern"),
                                ("Draw a screen", "screen"))),
    # -- Tools ▸ Objects (PLANO_OBJETOS_ABO.md, 02/12/2026): furniture and
    # interiors at real size — a window of its own (abo_win.py), no method
    _e("objects", "Objects", ()),
)}

#: The top bar's «Tools ▾» (his call, 2026-10-29): a drop-down of tools —
#: procedures, not building elements — set APART from the phases: never in
#: ``order()``, no ✔, picking one keeps the phase you are on.
TOOLS = Phase("tools", "Tools", "Procedures that make things along a path.",
              ("along", "patterns", "objects"))

#: what a phase button's hover menu lists, when not its elements (his call,
#: 07/11/2026): Project offers New / Edit project — the levels live in the
#: levels strip (N) and each level's window («levels» stays an element: its
#: help and its manual page)
MENU: dict[str, tuple[str, ...]] = {"project": ("new_project",
                                                "project_settings")}

PHASES: dict[str, Phase] = {p.key: p for p in (
    Phase("project", "Project",
          "Name, floors, floor height, structural system, units.",
          ("project_settings", "levels")),
    Phase("terrain", "Terrain",
          "Draw the plot and the ground. Nothing else can start before it.",
          ("plot", "plot_edit", "survey", "setbacks", "excavation", "fill",
           "excavation_edit", "ground")),
    Phase("structure", "Structure",
          "Columns, beams, slabs and footings of the current floor.",
          ("column", "beam", "slab", "slab_edit", "footing")),
    Phase("walls", "Walls",
          "Walls of the current floor, by axis, thickness and height.",
          ("wall", "wall_edit", "wall_import", "reference",
           "separator")),
    Phase("openings", "Openings",
          "Doors and windows placed on the walls.",
          ("door", "window", "void")),
    Phase("roof", "Roof",
          "Roofs, eaves and parapets over the top floor.",
          ("roof",)),
    Phase("documentation", "Documentation",
          "Plans, sections and elevations on sheets, exported to PDF.",
          ("studio", "update_all")),
)}

#: What the Lite leaves to ArchXQ IT Pro (his call, 2026-10-04): the
#: Lite draws the project, the terrain, the walls and the columns.
PRO_ELEMENTS = frozenset({
    "beam", "slab", "slab_edit", "footing",
    "wall_import",
    # a PDF page as a level's reference (an image: the Lite too — his OK,
    # 18/11/2026)
    "reference_pdf",
    "door", "window", "void",
    "roof",
    "rooms", "sheets", "section", "export", "studio", "update_all",
    # room separators: the rooms' (Pro)
    "separator",
    # the «Building elements» (his call, 2026-10-05: Pro)
    "ramp", "stair",
    # low walls & guards (his call, 2026-10-15: an extra, Pro)
    "guard",
    # glass grids (his go, 2026-10-15)
    "glazing",
    # blocks: a slab drawn as a block (his call, 2026-10-27: Pro)
    "block",
    # «Surroundings»: streets (his OK, 2026-10-25)
    "street", "surroundings",
    # … and paving on the plot (his OK, 26/11/2026)
    "paving",
    # Tools ▸ Along a path (his call, 2026-10-29: Pro)
    "along", "profile", "copy",
    # Tools ▸ Patterns (his call, 28/11/2026: Pro)
    "patterns", "pattern",
    # Interior ▸ Curtains & blinds (16/12/2026: Pro)
    "interior", "drapery",
    # Interior ▸ Ceilings (PLANO_FORROS.md, 20/12/2026: Pro)
    "fceiling",
    # (Tools ▸ Objects — the ABO furniture — is FREE in the Lite too, whole:
    # his call, 02/12/2026, released with its video)
})


def is_pro(key: str | None) -> bool:
    """True when ``key`` is an element only ArchXQ IT Pro draws."""
    return key in PRO_ELEMENTS


SYSTEMS = {
    "frame": "Frame (columns + beams)",
    "masonry": "Load-bearing walls",
}

#: The phases whose model parts can be shown / hidden in the view bar.
VISIBLE_PARTS = ("terrain", "structure", "walls", "openings", "roof")


def order(system: str) -> list[str]:
    """The phase path for a structural system."""
    mid = (["walls", "structure"] if system == "masonry"
           else ["structure", "walls"])
    return ["project", "terrain", *mid, "openings", "roof", "documentation"]


def reachable(key: str, done: set[str], system: str) -> bool:
    """Every phase is always open (his call, 2026-10-02): the phases are a
    GUIDE — the order and the ✔ show the way — never a lock. Real work is
    not linear (document the survey before the building, go back to the
    ground after the walls). What truly needs something first is the TOOL,
    and it says what is missing ("Draw the plot first")."""
    return key in PHASES


def next_open(done: set[str], system: str) -> str:
    """The first phase not yet done (the one the user should be on)."""
    for k in order(system):
        if k not in done:
            return k
    return order(system)[-1]
