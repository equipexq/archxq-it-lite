# ArchXQ IT Lite — architecture by phases for IngeTrazo

![ArchXQ IT — architecture by phases for IngeTrazo](docs/images/banner.jpg)

ArchXQ IT turns [IngeTrazo](https://ingetrazo.com) (the free, open-source
3D modeller) into an architecture workflow. You go through the project in
phases — **Project, Terrain, Structure, Walls, Openings, Roof,
Documentation** — and every element is drawn with real sizes, on real
levels. Walls join by themselves, the terrain is dug where the building
goes, and everything stays editable.

**The Lite is free and open source (GPL-3.0).** In English, Portuguese and
German.

![Walls in the Lite: straight, curved and round, a curtain wall, columns, two levels](docs/images/lite_walls_3d.jpg)
<sub>Everything above was drawn in the Lite: two levels, straight, curved and round walls with the library's looks, a curtain wall, a row of columns, and a pool dug in the plot.</sub>

## What the Lite does

- **Project and levels** — ground floor, floors above, basements; each
  level's height; the level below seen as a green *ghost* to draw over it.
- **Terrain** — the plot (rectangle, point by point, or from survey
  points), sloped plots and setbacks; **excavations and fills** with ramps
  and a depth per corner; **water in a pit** for a pool or a pond.
- **Walls** — straight, curved and round; outside / centre / inside
  alignment; corners, T's and crossings join by themselves. A library of
  walls (masonry, concrete, exposed brick, blocks, timber boards, glass
  block), **curtain walls**, walls with layers and **your own wall types**,
  each with its materials.
- **Columns** — one by one, in a row (by count or spacing) or in a grid;
  nine insertion points; their faces snap to the walls, the plot and the
  other columns.
- **Objects — 8 000 free 3D pieces of furniture and interiors** (Tools ▸
  Objects): sofas, chairs, tables, beds, lamps, rugs, plants and more,
  real products at real size, found by room, family and type and placed
  with one click (models: Amazon Berkeley Objects — Amazon.com, CC BY 4.0).
- **Plan view and elevations**, and **a picture as a level's reference**
  to trace a plan over it.
- **Help on every card**: right-click a library card for how to use it,
  its limits and what to do when something goes wrong.

| Terrain: a pool with water | Help on every card |
| --- | --- |
| ![A pool dug in the plot, with water](docs/images/lite_terrain_pool.jpg) | ![A library card's Help](docs/images/lite_card_help.jpg) |

A file made with the Pro opens in the Lite with everything visible and
kept: the Lite never removes what it cannot edit.

## ArchXQ IT Pro

The Pro adds everything a whole project needs: **doors and windows,
slabs, beams, footings, roofs, stairs and ramps, low walls and railings,
grid walls, curtains and blinds, designed ceilings**, textures on every material, rooms, **plan, section and
elevation sheets with PDF and DXF export**, a clean plan of your levels as
a PDF or a picture (the Reference Generator), walls traced over a DXF or a
PDF, paving and streets, quantities — and updates for every new IngeTrazo
version.

![A complete house made with ArchXQ IT Pro](docs/images/pro_house.jpg)

| A building with basements (Pro) | A plan sheet, made by the Pro |
| --- | --- |
| ![An office building with its doors, windows and slabs](docs/images/pro_corporate.jpg) | ![A plan sheet with rooms, doors, windows and dimensions](docs/images/pro_plan_sheet.jpg) |

→ **Get the Pro, and see the videos:** https://www.xq.com.br/archxq-it

## Install

The easy way (IngeTrazo 0.5.8 or newer): **Extensions ▸ Manage
extensions**, find **ArchXQ IT Lite** and install it.

By hand:

1. Download the zip from [Releases](https://github.com/equipexq/archxq-it-lite/releases)
   and unzip it: you get a folder `archxq_it_lite`. That whole folder is
   the extension — do not take the files out of it.
2. In IngeTrazo: **Extensions ▸ Open plugins folder**, and copy the
   `archxq_it_lite` folder there. (A Lite installed by hand before 0.10.2
   is in a folder `archxq_it`: delete that one.)
3. Close and open IngeTrazo again. Turn ArchXQ on with the **⏻ ArchXQ**
   switch at the top left of the 3D view.

Upgrading to the Pro: unzip the Pro's folder (`archxq_it_pro`) into the
plugins folder and restart — the Pro sets the Lite aside by itself. Your
files stay as they are.

What changed in each version: [CHANGELOG.md](CHANGELOG.md). Questions and
problems: https://www.xq.com.br/support?product=archxq-it

## Licence

GPL-3.0-or-later — see `LICENSE`. © Orlando Souza · XQ (www.xq.com.br)

The licence covers the code. It gives no rights to the ArchXQ and XQ names and
logos.
