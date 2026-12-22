# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Help popups: a small «?» button next to a title opens a short, plain
explanation. The popup closes on any click outside it or on Esc; it never
blocks the work behind it."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QFrame, QLabel, QToolButton, QVBoxLayout

from .style import BLUE

#: a stair's / ramp's railing (Pro) — said in both their topics
RAILING_HELP = (
    "<b>Railing</b> (Pro), in the library: <b>Handrail</b> (a tube on "
    "brackets), <b>Steel</b> (posts + balusters, bars or cables — never "
    "more than 11 cm open), <b>Glass</b> (on posts or frameless) or a "
    "<b>Low wall</b>. <b>Sides</b>: <b>Auto</b> gives a side along a wall "
    "a wall handrail, the free sides the railing. It follows the flight, "
    "goes round the landing and stays open where you step off; the hole "
    "in the floor above gets its own guard (1.05 m). Heights, the second "
    "handrail (0.70 m), posts: «Sizes & levels…».")

HELP: dict[str, tuple[str, str]] = {
    # the sky behind the 3D view (skyview.py / skywin.py, 14/11/2026)
    "sky": (
        "Sky",
        "A real sky picture behind the model, in the 3D view (perspective "
        "and parallel). It never shows in the plan, the elevations, hidden "
        "line, x-ray or the sheets, and it is not part of the "
        "model.<br><br>"
        "<b>Sky</b> on the view bar shows / hides it; its arrow <b>▾</b> "
        "opens this window. The choice is saved with the project, but it is"
        " not an undo step and it doesn't mark the file as changed. A new "
        "project starts with the default sky on.<br><br>"
        "<b>Pro:</b> more than 600 outdoor skies from Poly Haven (CC0), by "
        "family, with ★ favourites; <b>Your skies</b> takes your own 2:1 "
        "pictures (.hdr, .jpg, .png). A sky is downloaded once, when you "
        "pick it, and kept for all your projects.<br><br>"
        "<b>Rotation</b> turns the sky round the model, <b>Exposure</b> "
        "makes it brighter or darker, <b>Horizon</b> moves it up or down. "
        "<b>Ground</b>: <b>Plain</b> keeps the sky above the horizon and a "
        "plain ground in the picture's tone below it (best with a terrain);"
        " <b>Photo</b> shows the whole picture, its own ground too.<br><br>"
        "The sky is only a background: it doesn't light the model, and the "
        "sun's shadows keep their own direction."),
    "project": (
        "Project",
        "The data every drawing and sheet of the building reads: its name, "
        "who it is for, where it is, and how it is built.<br><br>"
        "<b>Start a project</b> once; edit it any time with "
        "<b>Edit project…</b>. Nothing in the model is created or "
        "changed by this phase."),
    "levels": (
        "Levels",
        "The storeys of the building, from the lowest basement to the top "
        "floor. Each one has a <b>height</b> (floor to floor); the "
        "<b>elevation</b> of each floor is worked out for you, starting "
        "from the ground floor's level.<br><br>"
        "The floor you work on is picked in <b>Floor</b>, on the top bar."),
    "system": (
        "Structural system",
        "<b>Frame</b>: columns and beams carry the building; walls only "
        "close it. The Structure phase is shown before Walls.<br><br>"
        "<b>Load-bearing walls</b>: the walls ARE the structure. The Walls "
        "phase is shown first.<br><br>The phases are a guide, never a "
        "lock: every one is always open."),
    "column": (
        "Column",
        "A column stands on its level's floor and goes up to the "
        "<b>underside of the slab above</b> (it follows the slab), or to "
        "a height of its own.<br><br>Its <b>section</b> is a rectangle "
        "(width × depth, turned by its angle) or round (Ø). Drawn one by "
        "one, in a row, in a grid — or <b>at the wall corners</b> in one "
        "click.<br><br>A <b>row</b> goes point by point, like a wall, and "
        "can close on its first point; it stays a group («Column row»): "
        "its window changes every column of it. A column of a row deleted "
        "stays out of it; one moved on its own leaves the row."),
    "beam": (
        "Beam",
        "A beam's <b>height includes the slab above</b>: its top is flush "
        "with the slab's top, the rest hangs under it (a 20×60 beam under a "
        "20 cm slab shows 40 cm below it). Beams join one another "
        "like walls (corners, T, crossings).<br><br>A beam over a wall of "
        "the same width hides inside it; a wider one shows.<br><br>"
        "<b>Insert</b>: the line you draw is the beam's axis (Centre), or "
        "its left or right face, looking the way you draw — Tab swaps the "
        "faces while drawing."),
    "slab": (
        "Slab",
        "A slab's <b>top</b> is its level's floor (or the offset you give "
        "it); its <b>thickness</b> goes down. The walls and columns of the "
        "level below stop at its underside; the beams go up into it, flush "
        "with its top.<br><br><b>Inside the "
        "walls</b> makes it in one click, to the walls' outer faces."
        "<br><br>An <b>excavation</b> makes its own slabs: on every basement "
        "it holds and on the ground floor over them, following its outline. "
        "Delete one you do not want — it stays away.<br><br>An "
        "<b>opening</b> (the last icon) is drawn inside a slab — "
        "<b>Drawn</b>: a rectangle, a rotated one, point by point or a "
        "circle. Click inside it: it is picked, with its grips; "
        "<b>Delete</b> closes it (or the slab's window: double-click it ▸ "
        "Openings ▸ «Close it» ▸ OK)."),
    "footing": (
        "Footing",
        "Footings hang under their level's slab: a <b>pad</b> under each "
        "column (square, never narrower than the column + 0.20), a "
        "<b>strip</b> under each wall or along each <b>row of columns</b>. "
        "<b>Depth</b> = how thick, going down from the slab's underside; in "
        "an excavation deeper than the floor, from its floor."),
    "ramp": (
        "Ramp",
        "A sloped slab between two levels — or the ground and a level. Set "
        "its <b>Top</b> and <b>Bottom</b> level, where your click is "
        "(<b>Starts at</b>: its bottom, or its top — a ramp from the "
        "street), the <b>width</b> and the "
        "<b>slope</b> (20 % for cars, 8 % for people): the length "
        "follows (or type the <b>length</b>: the slope follows). "
        "<b>Straight</b>, <b>L</b> (a 90° turn) or <b>U</b> (back beside "
        "itself), with a level <b>landing</b> between the two runs. Then "
        "click where it starts and the way it "
        "goes; <b>Tab</b> turns an L / U the other way.<br><br>The slab it "
        "goes through gets its hole by itself. A double-click on a ramp "
        "opens this window again.<br><br><b>From</b> = <b>The terrain</b>: "
        "it starts on the ground at its foot (read where you place it). "
        "<b>Set by ▸ By heights</b>: just the two elevations it goes "
        "between. <b>Build ▸ Solid</b>: filled down to the floor.<br><br>"
        + RAILING_HELP),
    # Interior ▸ curtains and blinds: its window's «?» (C5, 18/12/2026)
    "drapery": (
        "Curtains & blinds",
        "A curtain or a blind belongs to its <b>window</b> or door: moved, "
        "resized or deleted, it follows. By itself it hangs from the "
        "ceiling (under a cornice) to just over the floor, 20 cm past each "
        "side; a blind goes in the reveal when it fits.<br><br>"
        "<b>Model</b>: the curtains (wave, pleats, eyelets, sheer and "
        "blackout…), the blinds (roller, roman, venetian, honeycomb, "
        "shutters…). <b>Goes on</b>: one window, the whole wall, around the "
        "corner, or every window in the room.<br><br>"
        "<b>Material</b>: the fabric, its heading and folds. <b>Open</b>: "
        "how open, the leaves. <b>Place and size</b>: where it hangs from "
        "and down to, how far off the wall. <b>Rod, track and pelmet</b>: "
        "what holds it.<br><br>"
        "Selected, its <b>arrows</b> change it live: its ends, its top, its "
        "foot, how open it is.<br><br>"
        "On a plan sheet it is drawn as its symbol; the quantities count it "
        "(<b>Curtains</b>, <b>Blinds</b> — the fabric apart), and it goes to "
        "IFC as a shading device (Pro)."),
    # Interior ▸ ceilings: its window's «?» (F2, 21/12/2026)
    "fceiling": (
        "Ceilings",
        "A designed ceiling fills its <b>room</b>, wall to wall, hung 1 mm "
        "under the slab (or a plain ceiling) over it — the walls moved, it "
        "follows.<br><br>"
        "It is a stack of <b>levels</b>, each painted over the ones above "
        "it in the list: <b>From the walls</b> (a border, or all the way to "
        "the middle) or <b>A figure</b> (rectangle, diamond, circle, oval, "
        "coffers — one turned over it, a row of them), each at its own "
        "height — <b>Down from the ceiling</b>; its corners round, cut or "
        "<b>in steps</b>. Or <b>A shape you drew…</b>: a face drawn flat in "
        "IngeTrazo — a curve, a wave — becomes the level; <b>Edit "
        "outline</b> puts a level back in the drawing to change. "
        "<b>+ Add a level</b>, <b>Duplicate</b>, ▲ ▼ and <b>Remove</b> "
        "change the stack.<br><br>"
        "<b>Edge</b>: a lit cove (its LED for Blender or Twinmotion), a band "
        "round it, an inlaid strip, a <b>crown moulding</b> in its corners. "
        "<b>Finish</b>: its face and its sides, boards or slats, the ceiling "
        "above. <b>Pieces</b>: spots in rows or along a border, a rosette or "
        "a recess in the middle, a <b>curtain pocket</b> by the windows — "
        "the curtains under it go up into it.<br><br>"
        "Another <b>model</b> keeps the sizes and finishes you changed. "
        "Selected, its <b>arrows</b> change it live: how far in each level "
        "starts, how wide, how far down, a figure's size. In the sheets, "
        "each floor with one gets its <b>ceiling plan</b>, after the floor "
        "plans: each level's outline and its height, the spots. The "
        "quantities count its m², the steps, crowns, strips, LED and "
        "spots."),
    "glazing": (
        "Grids",
        "Squared glass: a frame round it, a grid of muntins, a pane in "
        "every cell held by a <b>glazing bead</b> on both faces — inside "
        "or outside alike (Pro).<br><br>"
        "Or <b>open</b>, no glass — a cobogó: <b>Square</b>, "
        "<b>Diamond</b>, <b>Lattice</b>, <b>Vertical slats</b>, "
        "<b>Horizontal slats</b>. The library: the cell (or the slats' "
        "spacing), the bar's width and depth, a frame or none, the colour. "
        "A grid too fine for the model (over 400 bars) has its cells made "
        "bigger.<br><br>"
        "<b>Security bars</b>: pick them, then click a window — they go on "
        "it, outside, in the wall's thickness, its size: change the window "
        "and they follow.<br><br>"
        "<b>In an Opening</b>: draw an Opening (a void) in a wall "
        "(Openings › Opening), then click it — the grid fills it, and "
        "follows it when the opening changes (its grips are the "
        "opening's). <b>Free</b>: two clicks — a partition, a screen "
        "between columns.<br><br>"
        "Pick its type in the library (Industrial, Aluminium, Partition), "
        "the panes by their <b>size</b> or by <b>columns × rows</b>, and "
        "<b>Glass from the outer face</b> to push the glass in or out "
        "inside the frame. Double-click it: its window — frame and muntin "
        "width / depth, the glass (tint, transparency, opaque), the beads."),
    "street": (
        "Surroundings — streets",
        "A <b>street</b> round the plot: asphalt, a <b>curb</b> and a "
        "<b>sidewalk</b> on each side (Pro) — the setting for a render.<br>"
        "<br><b>Along the plot</b>: click a <b>side of the plot</b> — the "
        "street runs along it, outside, 5 m past each corner; click the next "
        "side and the same street <b>turns the corner</b>. It follows the "
        "plot: change its widths and it stays off the plot.<br>"
        "<b>By axis</b>: click its axis <b>point after point</b>, as walls "
        "(<b>Enter</b> ends it, <b>C</b> closes it); <b>Line drawn</b>: "
        "its axis, or its sidewalk's edge with the street <b>outside</b> "
        "or <b>inside</b> it.<br><br>"
        "Where two streets <b>cross or meet</b>, the asphalt runs on and "
        "the curb turns the corner round (<b>Corner radius</b>, 5 m). The "
        "library: road width, sidewalk, curb height, which sidewalks "
        "(<b>Both</b> · <b>Plot side</b> · <b>None</b>), a yellow centre "
        "line. Select it: grips on its axis (moving one frees it from the "
        "plot). Double-click: its window — its <b>Road surface</b> level "
        "and its three materials (asphalt, curb, pavers)."),
    "paving": (
        "Surroundings — paving",
        "<b>Paving</b> on the plot's ground (Pro): a <b>path</b>, a "
        "<b>sidewalk round the house</b>, a <b>deck</b>, gravel, a parking, "
        "a <b>flower bed</b> — each with its own texture, following the "
        "slope exactly (it is part of the ground, never a piece laid on "
        "it).<br><br>"
        "<b>The library</b>: the card is what it is made of; <b>How</b>: a "
        "<b>shape</b> (rectangle, from its centre, rotated, point by point, "
        "circle), a <b>Path</b> (its axis point after point, as walls — "
        "<b>Enter</b> ends it, <b>C</b> closes it into a ring; its "
        "<b>Width</b>) or <b>Around the house</b> (one click on the house: "
        "a sidewalk all round its ground floor's walls, as wide as the "
        "library says — it follows them when they move).<br>"
        "<b>Height</b>: 0 flush with the ground, + raised (a deck comes "
        "15 cm up), − sunken (a bed).<br><br>"
        "Where pavings overlap, the <b>last one drawn</b> lies on top; an "
        "excavation opens through them; on a fill a paving follows its "
        "top. Select one: grips on its corners (a path: on its axis). "
        "Double-click: its window — card, height, width, live; its "
        "material (top and edges)."),
    "guard": (
        "Low walls & guards",
        "A <b>low wall</b>, a <b>low wall with a railing</b> over it, "
        "<b>glass</b> or <b>steel</b> — round a balcony, a void, an open "
        "stair, along a terrace (Pro).<br><br>"
        "Pick its type and height in the library on the right, then click "
        "<b>point after point</b> on the plan, as walls — any angle; a "
        "typed number lays the next point that far. <b>Enter</b> or a "
        "double-click ends it open, <b>C</b> (or the first point) closes "
        "it. <b>The line drawn is its</b> centre, or its left / right face "
        "(<b>Tab</b> swaps it while drawing): draw along a slab's edge.<br>"
        "<br><b>How</b> (library) — in one click: <b>Slab edge</b>: click a "
        "slab, its free edges (where no wall stands) get one, its outer "
        "face on the edge. <b>Round an opening</b>: click a slab's opening "
        "— it goes round, 5 cm back; where a stair or ramp arrives stays "
        "open. <b>Add a gap</b>: click on one — a passage that wide (drag "
        "its edges after; dragged shut, it is gone).<br><br>"
        "<b>Boundary wall</b>: the plot's wall — 2.00 m, a coping, "
        "<b>piers</b> at its ends, bends, steps and gaps (<b>Piers "
        "every</b>: at most that far apart; 0 = none).<br>"
        "<b>Add a gate</b>: click a gap — or a wall, and a gap that wide "
        "is opened with it. <b>Swing</b> (1 or 2 leaves, on hinges at the "
        "gap's edges) or <b>Sliding</b> (on a rail along the inside face); "
        "bars, a plate or slats; it opens into the plot (the side the "
        "house is on). Other options and a click on it again: changed. "
        "Shutting the gap takes its gate away.<br><br>"
        "On sloping ground (<b>Stands on</b> Auto / Ground) a low wall's "
        "<b>top</b> is <b>Stepped</b> — level steps, each one at most the "
        "step's height — or <b>Follows the slope</b>. Railings always "
        "follow it.<br><br>"
        "On the building's roof: <b>Stands on</b> <b>Roof</b> — it stands "
        "on top of its level's roof — on a pitched one its foot follows "
        "the slope, and a column can stand there too (its window: "
        "<b>Stands on</b> <b>The roof</b>). <b>Bottom above it</b>: its "
        "bottom face that high over what it stands on (with Floor: over "
        "the level's zero).<br><br>"
        "An open end that runs into a wall stops at the wall's face. "
        "Select it: <b>grips</b> on its points, its sides, its height and "
        "its gaps' edges — <b>Delete</b> with the mouse on a side's grip "
        "opens that side (a gap), on a gap's edge shuts it; double-click: "
        "its window (type, sizes, coping, "
        "infill, material)."),
    "stair": (
        "Stair",
        "A stair between two levels, defined from the bottom up. Set its "
        "<b>Top</b> and <b>Bottom</b> level, where your click is "
        "(<b>Starts at</b>: the bottom step, usually), the <b>width</b> and "
        "the highest "
        "<b>riser</b>: the count of risers follows, and the <b>tread</b> "
        "comes from Blondel's rule (2 risers + 1 tread = 63 cm) — or type "
        "it. <b>Straight</b>, <b>L</b> or <b>U</b>, with a landing; then "
        "click where it starts and the way it goes (<b>Tab</b> turns an L / "
        "U the other way).<br><br>The slab it goes through gets its hole by "
        "itself — or not: <b>Opening in the slab</b> (library) <b>None</b> "
        "keeps the slab whole, to draw an opening of your own.<br><br>"
        "Entrance steps from the pavement: <b>From</b> = <b>The terrain</b> "
        "(the ground at its foot), or <b>Set by ▸ By heights</b> with the "
        "two elevations.<br><br>"
        "<b>Build</b> (library): <b>Concrete</b> (a slab "
        "under the steps), <b>Open treads</b> (boards on two steel "
        "stringers) or <b>Solid</b> (filled down to the floor). In «Sizes & levels…»: the <b>landing after riser N</b> "
        "(Auto: halfway), a U's <b>gap between flights</b> (its well — the "
        "floor above opens over it too) and the <b>nosing</b> (2–3 cm).<br>"
        "<br>" + RAILING_HELP),
    "sheets": (
        "Drawings & sheets",
        "One click makes the building's drawings on IngeTrazo's own "
        "<b>sheets</b> (the <b>+</b> beside <b>Model</b>, down left): a "
        "<b>plan</b> of every level, cut at <b>Cut</b> over its floor; the "
        "four <b>elevations</b>; the <b>sections</b> A-A and B-B through the "
        "building. Each sheet has its frame at scale, the title block "
        "filled from the project, a scale bar and (plans) the north.<br><br>"
        "Go on in the sheet composer: dimensions, level marks, labels, "
        "notes. <b>Made again</b>, ArchXQ replaces only the sheets it made "
        "(what you added on them goes with them); your own sheets stay."),
    "wall_import": (
        "Walls from DXF",
        "<b>Import CAD</b> (the first icon): pick a DXF plan and the "
        "current level is <b>built from it</b>, in one click and one "
        "Ctrl+Z — walls from the double lines, doors and windows from the "
        "drawing's blocks (their type, size and swing side; sliding and "
        "glass doors too), columns, stairs from their tread lines, and the "
        "rooms named from the drawing's texts. Layers are read by their "
        "names, in English (A-WALL, A-DOOR…) and in Portuguese / Spanish "
        "(PAREDE, PORTA, JANELA, PILAR, ESCADA…). One plan per level: "
        "set the levels in the Project first, pick a level, import its "
        "plan.<br><br>"
        "Step by step instead: <b>Load</b> a DXF onto the current level — "
        "it is drawn in the plan as a reference (the model doesn't change; "
        "you can trace over it by hand too) — then <b>Make walls</b>: "
        "every pair of <b>parallel lines</b> between <b>Min</b> and "
        "<b>Max</b> apart is a wall, its thickness their distance; walls "
        "are carried to the walls they meet and joined. A <b>gap</b> in a "
        "wall's lines is an opening. Pick the drawing's <b>layer</b> of "
        "the walls when it has one.<br><br>Curved walls are not found yet "
        "(draw them by hand). DWG: save it as DXF first."),
    "reference": (
        "Image / PDF reference",
        "A picture to draw over, lying on the <b>level's floor</b>: a "
        "photo or a scan of a plan (PNG, JPG) — or a <b>PDF</b> page "
        "(Pro). It shows only while you work on that level, as its guide "
        "sheet; it is never geometry and never goes on the sheets. It is "
        "kept inside the file.<br><br>"
        "<b>Measure</b> gives it its true size: click the two ends of "
        "something whose length you know (a wall, a dimension line), type "
        "its real length + Enter. Drawn a little askew (under 5°), it is "
        "straightened too. Then click where that first point goes — a "
        "corner already drawn, the origin — or Esc to leave it where it "
        "is. <b>Place</b> moves it by a point. <b>Opacity</b>: it always "
        "covers the floor under it and what you draw stands over it; "
        "under 100 % it is lighter, so your lines stand out.<br><br>"
        "A <b>PDF</b> comes at the scale its page states (1:100, 1:50…; "
        "none: 1:100 — measure it). Its <b>lines</b> come with it: their "
        "ends pull the cursor, the wall tool traces between a wall's two "
        "lines, and <b>Walls from DXF ▸ Make</b> raises the walls from "
        "them; the lines of a wall's layers, inside it, are left out. An "
        "image has no lines to follow. Its line weights are its «layers» — the thickest pen is "
        "taken as the walls'.<br><br>"
        "The <b>level's window</b> has a <b>References</b> tab (the pencil "
        "icon in the bar opens it there): every reference of the level, "
        "with its size, its opacity, a PDF's paper scale and «Remove» — "
        "seen in the model as you change them, kept by OK in one Ctrl+Z. "
        "Its Load, Measure and Place close the window and the tool comes "
        "out in the view."),
    "rooms": (
        "Rooms",
        "Rooms are <b>found from the walls</b> by themselves: every space "
        "the walls close is a room (doors don't open it). Nothing to draw "
        "— move a wall and the rooms follow.<br><br>The table gives each "
        "room of the current level a <b>name</b>; its <b>area</b> (net, "
        "inside the walls) and perimeter are read. Ticked, the names go to "
        "the same rooms on the other levels (typical floors).<br><br>In the "
        "plan view each room shows its name and area; on the sheets too, "
        "with an <b>area schedule</b> (net and gross per level)."),
    "separator": (
        "Room separator",
        "A line between two rooms where there is <b>no wall</b>: the living "
        "room and the kitchen of an open plan become two rooms, each with "
        "its own <b>name</b>, <b>area</b> and <b>floor</b>.<br><br>"
        "<b>Draw</b>: click from wall to wall (more clicks bend it), Enter "
        "to finish. <b>Delete</b>: pick «Delete» (the eraser) under «Room "
        "separator» on the left, then click its dashed line. It is a line "
        "between ROOMS: outside the house it makes no floor and takes no "
        "material — a path or a patio on the ground is a Terrain ▸ «Fill / "
        "Platform».<br><br>"
        "<b>Its shape</b> (the bar on top): point by point, a rectangle "
        "(also from its centre, or rotated) or a circle — type «3.6;2.8» "
        "or the radius + Enter. Drawn inside a room without touching its "
        "walls, it makes a <b>zone</b>: a room of its own (a dining area, "
        "a round lounge), its area taken from the room around it.<br><br>"
        "Nothing of it is built in 3D: it is dashed in the plan and on the "
        "plan sheets."),
    "section": (
        "Section line",
        "Draw a section where you want it: two clicks in plan. You look "
        "across the line to its <b>left</b> (drawn left to right, you look "
        "up the plan); <b>Tab</b> turns the look round — the arrows at its "
        "ends show it. The section (C-C, D-D…) and its sheet are made at "
        "once, its mark appears on the plans.<br><br>The eraser removes "
        "the sections you drew; A-A and B-B are always made.<br><br>"
        "<b>Move a line</b>: in the plan (Documentation — any level, the "
        "Terrain too), click its <b>purple</b> line — drag "
        "its <b>ends</b> or its <b>arrow</b> (or type the distance); the "
        "small arrow on it flips the look; <b>Delete</b> removes "
        "one you drew. Its sheet is made again at once. A-A or B-B moved "
        "stays where you left it — the studio's <b>Back to automatic</b> "
        "puts it through the middle again. One cut, the whole building: "
        "IngeTrazo's own grey section marks are hidden while ArchXQ is on. "
        "<b>Double-click</b> a line = its section, in the studio. "
        "<b>See it in 3D</b>: with a line picked, leave the plan — the "
        "building is cut there while you work; <b>Esc</b> takes the cut "
        "off."),
    "export": (
        "Export",
        "<b>PDF</b>: every sheet of the document in ONE PDF, each page at "
        "its own paper — the sheet composer's own export.<br><br><b>DXF</b>"
        ": each drawing ArchXQ made in its own file (named as its sheet), "
        "true size in metres — a plan in the model's x, y; an elevation or "
        "a section with its true heights. Layers by line: A-CUT, A-PROFILE, "
        "A-EDGE, A-HIDDEN (dashed); and A-ANNO-ROOMS (names, areas), "
        "A-ANNO-DIMS (dimensions), A-ANNO-LEVELS. About 2 s per drawing."),
    "roof": (
        "Roof",
        "A roof rests on the <b>top of its level's walls</b> — put it on "
        "the top floor. <b>Over the walls</b> makes it in one click.<br><br>"
        "<b>Gable</b>: two slopes, the ridge along the long side (or the "
        "short), a triangle of wall closing each end. <b>Hip</b>: four "
        "slopes. A pitched roof covers the <b>rectangle</b> round what you "
        "draw — but a <b>hip</b> or <b>gable</b> roof over an <b>L</b> (6 "
        "corners at right angles) follows the L: hips at the outer corner, "
        "a valley at the inner one. A gable L: <b>Main wing</b> (in its "
        "window) keeps its gable at the corner, the other runs into it. "
        "<b>Flat</b>: a slab as drawn, with a <b>parapet</b> round "
        "it (0 = none). <b>Shed</b>: one slope; the end walls and the high "
        "wall rise to it. <b>Hidden</b>: the walls go on up as a parapet; "
        "inside, a slab, one or two low slopes of sheets (10°) and a "
        "<b>gutter</b> along each low side — the parapet's height is "
        "<b>Auto</b> (just over the ridge) or typed.<br><br>"
        "Beside <b>Roof</b>, the bar has: <b>Opening</b> (drawn over a "
        "roof, straight down through it), <b>Roof window</b> (a click on a "
        "slope), <b>Gutters</b> (a click on a roof), <b>Chimney</b> (a "
        "click on a slope: masonry with its cap, or a metal flue — its top "
        "60 cm over the roof within 3 m, the roof cut round it; drag its "
        "grip to move it; its window's fold <b>Chimneys</b>: size, cap, "
        "top and foot), <b>Dormer</b> (a click on a slope: its front "
        "there with the window chosen in the library, its own roof — "
        "Gable, Shed or Flat —, the roof opened under it; clicked on a "
        "dormer, it takes the bar's and the library's; drag its grip to "
        "move it; its window's fold <b>Dormers</b>: roof, width, "
        "front) and <b>Solar</b> (a click on a slope: it fills with solar "
        "panels — 228×113 or 170×100, portrait or landscape, on rails or "
        "built in —, 30 cm off its edges and round what stands on it, and "
        "they rearrange themselves when the roof changes; on a flat roof, "
        "tilted rows on frames looking to the <b>North</b> or the "
        "<b>South</b> (the project's), twice their height apart; clicked "
        "again, they take the bar's; its window's fold <b>Solar panels</b>: "
        "how many, watts, a flat roof's tilt — the quantities give their "
        "kWp).<br><br>Pick the type "
        "in the <b>library</b> on the right (with roofs selected, they "
        "change). <b>Slope</b> in degrees; <b>Eaves</b>: how far the "
        "eaves reach past the walls; <b>Gable ends</b>: how far past the "
        "end walls."),
    "door": (
        "Door",
        "A door sits in a straight wall: move along the wall and click. "
        "The wall is cut through for it (floor to its head) and a frame "
        "and its leaves go in.<br><br>Its <b>type</b> is picked in the "
        "<b>Library</b> (the strip on the right): <b>Swing</b> (hinged — "
        "<b>Opens In</b> to the wall's inside or <b>Out</b>; while placing, "
        "<b>Tab</b> swaps its hinge and <b>Shift+Tab</b> the way it opens), "
        "<b>Sliding</b> (a leaf on a rail along "
        "the inside face) or <b>Glass sliding</b> (glazed leaves in a slim "
        "frame, in two tracks); <b>1 or 2 leaves</b>. <b>Hinge · slides "
        "to</b>: the jamb it hangs on, or the side it slides to.<br><br>"
        "<b>Open</b> shows it open in 3D (0–100 %) — drag it with doors "
        "selected and they open as you go. In the plan a swing door is "
        "drawn with its leaf open and its swing; a sliding one with its "
        "leaves and an arrow.<br><br>"
        "<b>Its look</b>, in the library: the <b>Leaf</b> (Plain, Panels, "
        "Half glass, Glass — a swing door in glass is a french door), the "
        "<b>Handle</b> (none, Lever, Knob, Pull bar) and its colour, the "
        "<b>leaf's</b> and the <b>frame's</b> colours. Each one keeps its "
        "own colour in the Material tab (Leaf, Handles, Frame)."),
    "radial": (
        "Radial menu",
        "A click (Select tool) on a column, beam, footing, slab, ramp or "
        "stair opens this ring round it. <b>Move</b> · <b>Copy</b> (Move "
        "with Ctrl) · <b>Array</b>: place ONE copy, then type <b>x3</b> + "
        "Enter — with the <b>x</b> (3x and *3 too): three more, same step; "
        "<b>/3</b>: three between; «3» alone is a distance · <b>Rotate</b> "
        "· its <b>window</b> — IngeTrazo's own "
        "gestures: the element's record follows.<br><br>It goes with "
        "<b>Esc</b>, a click elsewhere or the pointer going away.<br><br>"
        "<b>F9</b> switches it off / on — also in <b>Settings › "
        "Display › Radial menu</b>."),
    "grips": (
        "On-screen grips",
        "Select ONE element with IngeTrazo's Select tool: small grips stand "
        "on it. <b>Squares</b> change a size, <b>arrows</b> move a side or "
        "the element across, a <b>circle</b> moves it freely.<br><br>"
        "<b>Drag</b> one: it changes live; let go — stored, one Ctrl+Z. "
        "Or <b>click</b> it: it follows the mouse, click again to put it "
        "down — easy to <b>type a size + Enter</b> (0.85 · 85 cm · 2'6\"). "
        "Steps of 5 cm, <b>Shift</b> = 1 cm; <b>Esc</b> puts it back.<br><br>"
        "<b>Magnets and guides</b>: near something to line up with, the grip "
        "sticks to it and a <b>magenta dashed guide</b> shows from what — "
        "«lined up»; onto a point, «joins».<br><br>"
        "<b>Walls</b>: the ends (the walls at that corner follow; one in "
        "line keeps its line) and an arrow across (the walls joined to it "
        "stretch). <b>Doors / windows</b>: sides = width, top = height, "
        "bottom = sill, centre = along the wall — lined up with the others "
        "in the same wall plane, on this floor and the ones above / below. "
        "<b>Columns</b>: the circle moves it (<b>↑</b> = up / down, "
        "<b>→ / ←</b> = one way only), a square on each face, its top and "
        "its foot. <b>Beams</b>: the ends (free: onto a column or another "
        "beam), an arrow across, its depth underneath. <b>Slabs</b>: the "
        "corners (free), an arrow on each side, up / down, its thickness. "
        "<b>Stairs / ramps</b>: the circle at its start moves it, a square "
        "on its side its width (the other side stays), the landing's far "
        "edge (L / U), a straight ramp's end its length (the slope "
        "follows). <b>Roofs</b>: a square outside each side — the eaves' "
        "overhang; on a gable roof the gable ends have their own."
        "<br><br>Off / on: <b>Settings › Display › On-screen grips</b>."),
    "views": (
        "Plan and elevations",
        "Beside <b>Plan view</b>: the plan and the four <b>elevations</b> "
        "(left, back, right, front — clockwise), square with the building, "
        "level and parallel; each keeps its own pan and zoom. The terrain "
        "in front? «Terrain» in the bar below hides it.<br><br>"
        "<b>X-ray</b> (the last icon): see through the faces. In an "
        "elevation — or the plan with X-ray — a click picks <b>through</b>: "
        "the details first (stairs, columns, beams, doors…), then walls "
        "and slabs; <b>click again on the same spot</b> for the next one "
        "behind; Shift adds. Then move it from the library's bars."),
    "library": (
        "Library",
        "What you draw, in pictures: pick a <b>type</b> (the cards) and its "
        "<b>parts</b> (the chips under them), then draw — the sizes stay in "
        "the options bar on top. The last type you used is already marked "
        "— its sizes too, even after IngeTrazo is closed: just draw if it "
        "is the one.<br><br>"
        "<b>Favourites</b>: the strip shows the types you keep there. "
        "<b>More</b> (the last card, with the +) opens every type — search it, "
        "pick a category; the <b>star</b> on a card puts it on the strip "
        "or takes it off, a click picks it without keeping it. On the "
        "strip, the mouse over a card shows a small <b>trash</b>: off "
        "the strip, nothing deleted. A type in use that is not a "
        "favourite shows dashed at the end, its star pins it. Your own "
        "wall and slab types are always all shown, under «Your types» — "
        "their trash DELETES the type (asked first; its walls keep the "
        "layers). <b>+ New type</b>, or a <b>double-click</b> on one of "
        "them, opens its window: the name, the layers and its section, "
        "large — and «Material»: what each layer is made of; every wall of "
        "the type wears it."
        "<br><br>With elements <b>selected</b>, "
        "their type is marked: click another card or chip and they change "
        "(one Ctrl+Z). The options bar shows their sizes too — change "
        "one and they follow.<br><br>"
        "<b>Editing many at once</b>: select several of a kind — "
        "Shift+click, the library's link «Select all … on this level» "
        "(one selected), or right-click ▸ Select all… Then a "
        "double-click on any of them opens its window for ALL of them: "
        "only what you change there goes to each (one Ctrl+Z). The name "
        "and the place stay each one's own. A value that differs among "
        "them is outlined in amber — left as it is, each keeps its own. "
        "One it doesn't fit (no room in its wall) stays as it was, named "
        "in the message. With one selected, its window offers «Select "
        "all …» on top.<br><br><b>Size bars</b> (doors, windows, "
        "stairs, ramps): drag — the selected ones follow live, the bar pulls "
        "to the usual sizes (a door's 0.80, 0.90…), <b>Shift</b> = "
        "centimetre by centimetre; it stops where the wall has no more "
        "room. The field beside it takes an exact one (0.85 · 85 cm · "
        "850 mm + Enter). Double click on a bar: its default. Let go: one "
        "Ctrl+Z.<br><br><b>Move bars</b>, for what is selected: one door or "
        "window — <b>Along the wall</b> (its edge from the wall's start; it "
        "slides with its hole and stops at the next opening; double click: "
        "centred); a stair or ramp — <b>Move along</b> / <b>Move across</b> "
        "its own way (up to 1 m a go; the bar comes back to 0).<br><br>"
        "Greyed items are on the way: they "
        "switch on with the coming updates.<br><br><b>On-screen grips</b>: "
        "one element selected shows grips on it — drag them (see «On-screen "
        "grips» in the Help).<br><br>IngeTrazo's own "
        "<b>Move</b> (M), <b>Copy</b> (Ctrl + Move, arrays ×3 / 3), "
        "<b>Rotate</b> (Q) and <b>Scale</b> (S) work on ArchXQ's columns, "
        "beams, footings, slabs, ramps and stairs: their records follow — "
        "slab openings, materials, everything."),
    "window": (
        "Window",
        "A window sits in a straight wall, its <b>sill</b> measured from "
        "the level's floor: the wall is cut for it (with its sill and "
        "lintel), and a frame with glass goes in.<br><br>Its <b>type</b>, "
        "in the library: <b>Fixed</b> · <b>Sliding</b> (2, 3 or 4 glazed "
        "leaves in two tracks) · <b>Casement</b> (1 to 6 leaves, each "
        "<b>Fixed</b> or hinged on its left / right — «Leaf 1…6», seen from "
        "inside, a mullion between two that do not part in the middle; they "
        "open <b>In</b> or <b>Out</b> — <b>Shift+Tab</b> while placing) "
        "· <b>Awning</b> (maxim-ar: one leaf hinged at its top, pushed out) "
        "· <b>Shop window</b>. <b>Open</b> shows it open in 3D. White "
        "aluminium by default — the Material tab changes it.<br><br>"
        "<b>Pivot</b> (basculante): horizontal panes, each turning on its "
        "middle — the panes by its height, or 2 to 6. A sliding window can "
        "have <b>Louvres</b> (veneziana): 3 leaves (2 louvred + 1 glass) or "
        "6 (4 + 2), the louvres outside. A casement can have a lever; the "
        "<b>Frame colour</b> chips: White, Black, Bronze, Silver, Wood."
        "<br><br><b>Shape</b>: Rectangle, Round arch, Segmental arch, "
        "Pointed arch, Gable top, Trapezoid, Triangle, Circle, Oval — its "
        "width × height is the shape's box; an arch's or a gable top's "
        "<b>Rise</b>, a trapezoid's <b>Top width</b>. Under an arch or a "
        "gable top the leaves stay in the rectangle, a fixed light over "
        "them; the other shapes are fixed glass."
        "<br><br><b>Round the corner</b>: a window can go on round a corner "
        "into the wall joined there — in its window (<b>Position</b> tab), "
        "or placed from the library with the pointer at a joined end. Both "
        "walls are opened through the corner; its width on each wall is "
        "measured to the corner's outside. A fixed one meets glass to "
        "glass; one that opens has a post at the corner."),
    "void": (
        "Opening",
        "An opening with nothing in it — a passage, an arch without a "
        "door: the wall is simply cut, from its sill to its head.<br><br>"
        "Its window (double-click) gives it a <b>Shape</b> too — a round "
        "arch, a circle, an oval…"),
    "wall": (
        "Wall",
        "A wall is the <b>line you drew</b>, a <b>thickness</b> and a "
        "<b>height</b>. Its joins with the walls it meets are made for you "
        "(corners, T, crossings), and made again whenever one changes.<br><br>"
        "<b>Alignment</b> puts its outer face, its centre or its inner face "
        "on the line drawn — so a new thickness never moves that face. "
        "<b>Side</b> says which side of the line is the building's inside.<br>"
        "<br><b>Height</b>: the level's (it follows the level) or its own (a "
        "low wall, a parapet). <b>Length</b> stretches a straight wall from "
        "its end; its start stays.<br><br><b>Top</b> (a straight wall): "
        "<b>Flat</b>, <b>Sloped</b> (its height at each end) or a <b>Gable"
        "</b> (and its ridge: how high, where). In 3D, drag the arrow up at "
        "one end: the wall slopes — Shift when you take it, and the joined "
        "wall's end goes too.<br><br><b>Drawing in 3D</b>: picked, the wall "
        "tool opens the plan; leave the plan and it goes on drawing in 3D, "
        "on the floor of the level you work on — whatever the cursor is "
        "over. Look down at the floor: a camera too low refuses. The plan "
        "stays the precise way.<br><br>"
        "<b>The look of YOUR wall types</b>: on a wall of one of your "
        "types, the textures and colours picked in its window's Material "
        "tab are the TYPE's — every wall of that type takes them at once, "
        "and the next ones drawn with it come out already dressed. A split "
        "or a copy keeps the look too. To give some walls another look, "
        "save them as a new type."),
    "north": (
        "North",
        "The angle of the project north, clockwise from the top of the "
        "plan (the green axis). It turns the north arrow on the sheets and "
        "the sun; it never turns the model."),
    "ground_level": (
        "Ground floor level",
        "The height of the finished ground floor over the plot's datum "
        "(0.00). On flat ground, 0.00 — or a raised floor, 0.10 to 1.00 "
        "over the ground: under its outside walls the foundation walls go "
        "down to the ground by themselves («Raised floor», just below)."),
    # a RAISED FLOOR (#32, Sept — 01/12/2026, Pro)
    "raised_floor": (
        "Raised floor",
        "The ground floor standing over the ground. <b>Auto</b>: under "
        "every outside wall a concrete foundation wall goes down to the "
        "ground and <b>Into the ground</b> (0.10) — or onto the strip "
        "footing under it; the columns go down to their pad footings. "
        "<b>Off</b>: none, the walls end at the floor slab.<br><br>"
        "One wall without it (a porch's open side): select it, "
        "<b>Foundation: Off</b> in the Library. The usual heights in one "
        "click: Structure ▸ Footing, its Library «Raised floor»."),
    "documentation": (
        "Sheet defaults",
        "Paper, orientation and scale used when sheets are generated. Each "
        "sheet can still be changed on its own later."),
    "terrain": (
        "Terrain",
        "Draw the plot first: everything sits on it, and the next phases "
        "open once it exists."),
    "settings": (
        "Settings",
        "Your preferences for ArchXQ: what is shown while you work and the "
        "default sizes of new things. They are kept on this computer and "
        "apply to every project; the project's own data lives in its "
        "file."),
    "plot_dims": (
        "Plot dimensions",
        "The length of each side of the plot, written on the model.<br><br>"
        "<b>Always</b> (the default): whenever ArchXQ is on — in a "
        "basement's plan, its excavations' figures too. <b>In the Terrain "
        "phase</b>: only while you work on the terrain. <b>Off</b>: never."),
    "ground_thickness": (
        "Ground thickness",
        "How deep the ground block under the plot goes, from the plot "
        "surface down. Used for new plots; a drawn plot changes it in "
        "Terrain › Ground."),
    "ground": (
        "Ground",
        "The block of earth under the plot. Its thickness is how deep it "
        "goes below the surface; basements and excavations will cut into "
        "it."),
    "plot_table": (
        "Plot — sides and heights",
        "Each row is a corner (its number is on the model) and the side "
        "that leaves it. The row you are on lights up on the model in "
        "<b>blue</b>: its corner and its side.<br><br>"
        "<b>Length</b>: type each side's length from the deed, in any "
        "order. Every other side keeps its length; the <b>closing</b> side "
        "(dashed) and the side before it swing to close the plot, so one "
        "pass through the table is enough.<br><br>"
        "<b>Angle</b>: comes from your drawing. Set it only if the deed "
        "gives it; the angles around the closing side are worked out.<br>"
        "<b>Height</b>: the ground at that corner. Different heights slope "
        "the plot's surface; the bottom of the ground stays flat. The "
        "surface is cut the smoothest way; to make it fold on a line of "
        "your own, use <b>Edit plot › Fold line</b>.<br><br>"
        "If the lengths cannot close, the table says by how much. "
        "<b>Apply</b> is one Ctrl+Z. Double-click the plot to open this "
        "table."),
    "setbacks": (
        "Setbacks",
        "How far from the plot's edges you may build — the city's rule. "
        "With <b>Mark front sides</b>, click the side that faces the street "
        "(a corner plot: both). The side facing away becomes the "
        "<b>back</b>, the others the <b>sides</b>; each takes its distance "
        "from here.<br><br>"
        "A side with a rule of its own: point at it with the tool, type the "
        "distance + Enter (Delete gives it back its role's).<br><br>"
        "The <b>buildable area</b> shows dashed on the model, always; the "
        "setback figures follow the Settings' plot dimensions."),
    "excavation": (
        "Excavation",
        "A pit opened in the ground — for a basement, a foundation, a "
        "ramp. Draw it inside the plot (Terrain › Excavation, on the left); "
        "the options bar sets its bottom before you start.<br><br>"
        "<b>Bottom</b>: a <b>depth</b> under the ground (flat, under the "
        "lowest ground around it), <b>under a level</b>'s floor (it "
        "follows the level), <b>at an elevation</b>, or <b>per corner</b> "
        "— each corner its own bottom: a <b>ramp</b>, a sloped pit. A "
        "corner at the ground's own height starts the ramp from the "
        "surface.<br><br>"
        "<b>Wall</b> (each side): 90° = a vertical wall (a retaining "
        "wall); less = a <b>slope</b> opening outward until it meets the "
        "ground (45° is a usual batter).<br>"
        "<b>Ramp</b> (on the left): click where it starts, then which way "
        "it goes down — its length comes from the slope (%).<br>"
        "Excavations that overlap <b>merge</b>: each part dug to the "
        "deepest one.<br><br>"
        "Double-click the excavation (or its row in the outliner) to open "
        "this window; Ctrl+Z undoes every change."),
    "survey": (
        "Survey points",
        "The ground <b>as measured</b>: points inside the plot, each with "
        "its elevation. The ground then passes through every one of them "
        "and through the plot's corners — the surveyor's triangles (a "
        "TIN); fold lines are kept.<br><br>"
        "<b>Import file…</b>: a text file from the surveyor (CSV, TXT): "
        "one point per line — a name or number (optional), X, Y, "
        "elevation; commas, semicolons, tabs or spaces. Pick the order "
        "(some files give North first), the elevation that is your "
        "±0.00 (the lowest metre by default, for absolute elevations), "
        "and where they go: points far from the plot (UTM) are moved onto "
        "it.<br>"
        "<b>Add point</b> (on the left): click on the plot — or type an "
        "elevation + Enter with the cursor where it goes. Over a point, "
        "type a number + Enter to change its elevation.<br>"
        "<b>Delete point</b>: click it.<br><br>"
        "Points outside the plot are kept but don't count (greyed). "
        "Excavations and fills follow the new ground. Ctrl+Z undoes every "
        "change."),
    "fill": (
        "Fill / Platform",
        "Earth brought in: the ground raised to a <b>platform</b> — to "
        "level a sloping plot, lift a terrace, build an embankment. Draw "
        "it inside the plot (Terrain › Fill / Platform, on the left); the "
        "options bar sets its top before you start.<br><br>"
        "<b>Top</b>: a <b>height</b> over the ground (flat, over the "
        "highest ground around it), <b>under a level</b>'s floor, <b>at "
        "an elevation</b>, or <b>per corner</b> — a sloped platform. "
        "Where the ground is already higher than the top, nothing is "
        "added.<br><br>"
        "<b>Edge</b> (each side): 90° = a vertical edge (a retaining "
        "wall); less = a <b>slope</b> going down outward until it meets "
        "the ground (45° usual).<br>"
        "A fill and an excavation can overlap: the excavation wins — a pit "
        "dug through the platform.<br><br>"
        "Double-click the fill (or its row in the outliner) to open this "
        "window; Ctrl+Z undoes every change."),
    "level": (
        "Level",
        "One storey of the building. Its <b>height</b> is floor to floor; "
        "the <b>elevation</b> is worked out from the levels under it.<br><br>"
        "<b>New level</b> (also the levels strip's «＋ New level»): "
        "<b>＋ Level on top</b> puts one over the highest level, "
        "<b>＋ Basement</b> one under the lowest — as high as it; the "
        "default names (Level 2, Basement 1…) renumber themselves.<br>"
        "<b>Delete level</b>: only an empty level, and never the ground "
        "floor. Ctrl+Z brings a deleted level back.<br><br>"
        "<b>Show</b>: this level's slabs, columns &amp; beams, footings, "
        "walls, openings, ramps &amp; stairs — untick one and it hides at "
        "once, on this level only (the other levels keep theirs). It stays "
        "in the file; the level's eye turns dim with an open pupil while "
        "something is hidden.<br><br>"
        "<b>Ghost</b> (the two-floors icon on each level's row in the "
        "levels strip): that level drawn in green in the plan of the "
        "one you work on — to line walls and columns up with it. Turn on as "
        "many as you like; only seen, never picked.<br><br>"
        "<b>Guide sheet</b> (the grid icon on the row): that level's floor "
        "in 3D as a see-through blue plate with a 1 m grid — stronger, with "
        "a cross at the cursor, while you draw walls on it in 3D. Off, it "
        "never shows. Only seen: not in the model, the sheets or the "
        "snap.<br><br>"
        "Only the sheet of the level you work on shows, and it lies BEHIND "
        "what stands on that floor — walls, columns, stairs and the levels "
        "above hide it, as a real floor plate.<br><br>"
        "Switching a level's sheet on makes it the level you work on, so "
        "the sheet shows at once.<br><br>"
        "The plan shows <b>only the level you work on</b> — nothing of "
        "the levels over or under it, whatever hole or stair; the Terrain "
        "is a level too (on it: the plot, its pits, the streets, and "
        "whatever is not ArchXQ's: people, objects of your own — on any "
        "other level all of that is hidden, its figures too; it shows in "
        "3D). Another one shows only as a "
        "ghost; the Terrain's ghost is its outlines.<br><br>"
        "Open this window with the ✎ on the level's row in the levels "
        "strip (N), or double-click the row."),
    "level_height": (
        "Height",
        "Floor to floor: from this level's finished floor to the next "
        "one's. The levels above move with it."),
    # the «?» by «Your types» on the library (his ask, 10/11/2026: the
    # «+ New from a face» link said nothing of the how — now an «Add» card)
    "yours_profile": (
        "Your profiles",
        "A profile of your own, from its cut:<br><br>"
        "<b>1.</b> Draw the cut — the profile's section — as <b>one flat "
        "face</b> with IngeTrazo's tools (lines, arcs), in its real size, "
        "anywhere in the model.<br><br>"
        "<b>2.</b> Click <b>Add</b>, then click the face (or select the "
        "face first, then <b>Add</b>).<br><br>"
        "<b>3.</b> Its window: a name, the side the wall is on, a category "
        "— OK.<br><br>"
        "It is kept in your library, for every project, and the next ones "
        "are drawn with it. The face drawn stays as it is; its holes are "
        "left out.<br><br>"
        "Double-click its card: its name and category. Its trash: off your "
        "library (the ones placed stay)."),
    # R3 lot 2 (06/12/2026): his roof profiles (roofuser.py)
    "yours_roof": (
        "Your roof profiles",
        "A roof profile of your own — a profile roof's section:<br><br>"
        "<b>1.</b> Make a profile roof as you want it: its grips, the "
        "right-click on a slope, its window's <b>Shape</b> tab (arcs, "
        "rounded and cut corners), its bays, coverings and ends.<br><br>"
        "<b>2.</b> Select it and click <b>Add</b> (or, in its window's "
        "<b>Shape</b> tab, <b>Save as roof profile…</b>): a name — "
        "OK.<br><br>"
        "It is kept in your library, for every project. Picked, the next "
        "roofs are of it and the selected ones become it — a copy: "
        "changing a roof never changes the profile, nor the profile the "
        "roofs.<br><br>"
        "Double-click its card: its name. Its trash: off your library (the "
        "roofs made with it stay)."),
    "yours_wall": (
        "Your wall types",
        "A wall type of your own — its layers (a finish, the block, the "
        "plaster…):<br><br>"
        "<b>1.</b> Select a wall to start from (or none: the next one's "
        "thickness).<br><br>"
        "<b>2.</b> Click <b>Add</b>: its window — a name and its "
        "layers.<br><br>"
        "<b>3.</b> OK: its card is here. Picked, the next walls are of it "
        "and the selected ones become it.<br><br>"
        "Double-click its card: its name and layers. <b>Import…</b> / "
        "<b>Export…</b>: your types to a file and back — another project, "
        "another PC."),
    # P2 (29/11/2026): his own patterns, drawn in IngeTrazo
    "yours_pattern": (
        "My patterns",
        "A pattern of your own — drawn in its window, or from a drawing in "
        "IngeTrazo:<br><br>"
        "<b>1.</b> Click <b>Add</b>: a blank cell. Draw in it with "
        "<b>Line</b>, <b>Rectangle</b>, <b>Circle</b> and <b>Arc</b>; "
        "<b>Select</b> to move (drag, arrows), <b>Erase</b> to take away. "
        "The points snap to the cell's corners and middles, its "
        "<b>Divisions</b> and what you drew (Shift: free). Ctrl+Z / Ctrl+Y: "
        "undo and redo in the window. <b>Cell</b>: its size.<br><br>"
        "<b>2.</b> Or in IngeTrazo, on any flat plane: a <b>rectangle</b> "
        "— the cell, at its real size (a 30 cm cell = a 0.30 module) — and "
        "the drawing inside it; select it all, then click <b>Add</b>: it "
        "opens in the window, to go on drawing.<br><br>"
        "<b>3.</b> Its window: <b>Bars</b> (every line a bar) or "
        "<b>Pierced</b> (the closed shapes cut out of a sheet); the grid "
        "(Square, Brick, Half up); a mirror (draw ½ or ¼); the bar's width "
        "and the module. The checks say what to fix — a piece that would "
        "fall is shown in red.<br><br>"
        "It is kept in your library, for every project, and in this "
        "project (the file opens on another PC with it). Your drawing "
        "stays as it is.<br><br>"
        "Double-click its card: edit it (its walls follow). Right-click "
        "it: <b>Edit…</b>, <b>Rename…</b>, <b>Duplicate</b> (a copy to "
        "change), <b>Export…</b> (this one alone), <b>Delete…</b>. A "
        "pattern of ArchXQ's: right-click its card, <b>Duplicate as "
        "mine…</b>. <b>Import…</b> / <b>Export…</b> below the cards: "
        ".xqpat files with all of yours — to a colleague, another PC."),
    "yours_slab": (
        "Your slab types",
        "A slab type of your own — its layers (the floor finish, the "
        "screed, the slab…):<br><br>"
        "<b>1.</b> Select a slab to start from (or none: the next one's "
        "thickness).<br><br>"
        "<b>2.</b> Click <b>Add</b>: its window — a name and its "
        "layers.<br><br>"
        "<b>3.</b> OK: its card is here. Picked, the next slabs are of it "
        "and the selected ones become it.<br><br>"
        "Double-click its card: its name and layers. <b>Import…</b> / "
        "<b>Export…</b>: your types to a file and back — another project, "
        "another PC."),
}


class _Popup(QFrame):
    def __init__(self, title: str, body: str, parent=None) -> None:
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setObjectName("axq_help")
        self.setStyleSheet(
            "QFrame#axq_help { background: #23262b; border: 1px solid "
            f"{BLUE}; border-radius: 6px; }}"
            "QLabel { color: #e8eaed; background: transparent; }"
            "QLabel#t { font-weight: bold; color: white; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        t = QLabel(title)
        t.setObjectName("t")
        lay.addWidget(t)
        b = QLabel(body)
        b.setWordWrap(True)
        b.setTextFormat(Qt.RichText)
        b.setFixedWidth(300)
        lay.addWidget(b)


def show_help(topic: str, anchor) -> None:
    from .i18n import tr, tr_long
    title, body = HELP.get(topic, (topic, "No help written yet."))
    pop = _Popup(tr(title), tr_long(body), anchor)
    pop.adjustSize()
    pos = anchor.mapToGlobal(QPoint(0, anchor.height() + 4))
    screen = anchor.screen().availableGeometry()
    x = min(pos.x(), screen.right() - pop.width() - 8)
    pop.move(max(screen.left() + 8, x), pos.y())
    pop.show()


def help_button(topic, parent=None) -> QToolButton:
    """``topic``: a HELP key, or a callable returning one (for a panel
    whose subject changes)."""
    b = QToolButton(parent)
    b.setText("?")
    b.setToolTip("Help")
    b.setFocusPolicy(Qt.NoFocus)
    b.setFixedSize(18, 18)
    b.setStyleSheet(
        "QToolButton { color: #9aa5b1; border: 1px solid #5b6470; "
        "border-radius: 9px; font-weight: bold; font-size: 11px; "
        "background: transparent; padding: 0; }"
        f"QToolButton:hover {{ color: white; border-color: {BLUE}; "
        f"background: {BLUE}; }}")
    b.clicked.connect(
        lambda: show_help(topic() if callable(topic) else topic, b))
    return b
