# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The drawing tools' side of the ONE snapping engine (``snapcore``): what a
tool gives it and what is done with its answer. A tool mixes ``CoreSnap`` in
before its plottools class and says WHAT can hold its point (``core_walls``,
``core_centred``, ``core_run``…) — how the point is chosen is the same in
all of them (PLANO_ALINHAMENTO_UNICO, 24/11/2026)."""
from __future__ import annotations

import math
from types import SimpleNamespace

from . import compat, plottools
from . import snapcore as SN

#: what the host's soft kinds are (its point is the cursor's)
SOFT = frozenset({"none", "ground", "axis", ""})
#: the mark's name by the cursor (the same in every tool)
#: the host's middles of an edge
MIDDLES = frozenset({"midpoint", "arc_midpoint"})

NAMES = {("cross", "face"): "Face's corner", ("line", "face"): "Wall's face",
         ("cross", "ghost"): "Ghost's corner",
         ("line", "ghost"): "Ghost's line", ("line", "edge"): "Edge",
         ("cross", "guide"): "Guides' crossing",
         ("line", "guide"): "Guide line", ("cross", "cross"): "Crossing",
         ("cross", "middle"): "Middle", ("cross", "magnet"): "Centre point",
         ("line", "foot"): "Footing's line",
         ("cross", "pit"): "Excavation's corner",
         ("line", "pit"): "Excavation's side",
         ("line", "flush"): "Face flush"}
for _k in ("centre", "joint", "gcentre", "gjoint"):
    NAMES["cross", _k] = "Centre lines' corner"
    NAMES["line", _k] = "Wall's centre line"


def _walls_key(walls) -> tuple:
    """Changes when a wall does (the tool stays out, the walls change)."""
    return tuple((w.get("id"), tuple(w.get("a") or ()),
                  tuple(w.get("b") or ()), w.get("t"), w.get("align"),
                  w.get("side"), w.get("kind")) for w in walls)


class CoreSnap:
    """See the module. The plottools tool gives ``viewport``, ``z``,
    ``_anchor()``, ``_align_sources()``, ``_on_grid()``."""

    #: drawn point after point: the red / green lines of the LAST one lead
    core_run = True
    #: the ghost's corners are weighed here (``plottools._ghost_pull`` off)
    no_ghost_point = False

    # -- what the tool says ----------------------------------------------------
    def core_walls(self) -> list:
        """The level's walls."""
        mine = getattr(self, "existing", None)
        return list(mine() if callable(mine) else ())

    def core_faces_only(self) -> bool:
        """The walls' faces, not their centre lines (a wall by its face)."""
        return False

    def core_centred(self) -> bool:
        """Drawn by its centre line, to be joined to another's (a wall)."""
        return False

    # -- over a door / a window -------------------------------------------------
    #: () → the level's doors and windows (set by ui): over their span
    #: their own snaps (trim, frame, glass) no longer lead — the wall's
    #: faces' corners do (openingpull; his corner window, 23/11/2026)
    openings = None
    _op = None                           # (key, zones, faces' corners)

    def core_over_openings(self) -> bool:
        return True

    def _op_data(self):
        from . import openingpull as OP
        try:
            walls = self.core_walls() + list(self.core_under())
            ops = list(self.openings() if callable(self.openings) else ())
            key = (_walls_key(walls), tuple(
                (o.get("id"), o.get("wall"), o.get("pos"), o.get("w"),
                 o.get("corner"), o.get("w2")) for o in ops))
            if self._op is None or self._op[0] != key:
                zs = OP.zones(walls, ops)
                self._op = (key, zs, OP.corners(walls) if zs else [])
        except Exception:  # noqa: BLE001 — never in the way
            self._op = (None, [], [])
        return self._op[1], self._op[2]

    def _over_opening(self, ctx):
        """Over a door's / window's span: the host's snap there (its trim,
        frame, glass…) let go — the cursor's point instead — and a wall
        face's corner near the cursor. → (ctx, corner or None)"""
        from . import openingpull as OP
        if self.viewport is None or self.openings is None \
                or not self.core_over_openings():
            return ctx, None
        zs, cs = self._op_data()
        if not zs:
            return ctx, None
        snap = getattr(ctx, "snap", None)
        kind = getattr(snap, "kind", "") or ""
        if kind in OP.KEEP_KINDS:
            return ctx, None
        here = plottools._xy(ctx)
        cur = OP.cursor_on_plane(self.viewport, ctx, self.z)
        raw = [cur.x(), cur.y()] if cur is not None else here
        if not (OP.inside(zs, raw) or OP.inside(zs, here)):
            return ctx, None
        if kind not in OP.SOFT_KINDS:
            placed = getattr(self, "pts", None) or ()
            if OP.on_corner(cs, here) or any(
                    math.dist(here, q) <= OP.SAME for q in placed):
                return ctx, None         # the wall's own / a corner placed
            if cur is None:
                return ctx, None
            ctx = OP.Unsnapped(ctx, cur)
        scr = getattr(ctx, "screen", None)
        if scr is None:
            return ctx, None
        k = OP.nearest(cs, (scr.x(), scr.y()),
                       lambda x, y: compat.to_pixel(self.viewport, x, y,
                                                    self.z))
        return ctx, k

    # -- the candidates ----------------------------------------------------------
    _sn = None                           # (key, the level's)
    _sg = (None,)                        # (key, the ghost's…)

    def core_more(self) -> list:
        """[Cands] of the tool's own, beside the walls and the ghost's (a
        structure tool: the columns' centres, the footings' lines…)."""
        return []

    def core_under(self) -> list:
        """The walls it is drawn over, beside ``core_walls`` (a beam's)."""
        return []

    _su = None                           # (key, the walls' under it)

    def _core_cands(self, snap) -> list:
        walls = self.core_walls()
        faces, joint = self.core_faces_only(), self.core_centred()
        key = (faces, joint, _walls_key(walls))
        if self._sn is None or self._sn[0] != key:
            self._sn = (key, SN.of_walls(walls, joints=joint,
                                         centres=not faces))
        out = [self._sn[1]] + list(self.core_more())
        under = self.core_under()
        if under:
            key = (faces, joint, _walls_key(under))
            if self._su is None or self._su[0] != key:
                self._su = (key, SN.of_walls(under, joints=joint,
                                             centres=not faces))
            out.append(self._su[1])
        if not self.no_ghost_point:
            gl = plottools.GHOST.get("loops") or ()
            gw = plottools.GHOST.get("walls") or ()
            key = (id(gl), len(gl), id(gw), len(gw), faces, joint)
            if self._sg[0] != key:
                self._sg = (key, SN.of_loops(gl, walls=gw if joint else ()),
                            SN.Cands() if faces else
                            SN.of_walls(list(gw), "ghost", joints=joint))
            out += self._sg[1:]
        extra = SN.Cands()
        lines, points = plottools._guide_lines(self.viewport)
        for i, (x, y, dx, dy) in enumerate(lines):
            extra.lines.append(((x, y), (dx, dy), -1e6, 1e6, "guide",
                                None, None))
            for other in lines[i + 1:]:
                q = plottools._cross((x, y, dx, dy), other)
                if q is not None:
                    extra.point(q, "guide")
        for q in points:
            extra.point(q, "guide")
        if (getattr(snap, "kind", "") or "") == "on_edge":
            self._edge_side(snap, extra)
        return out + [extra]

    @staticmethod
    def _edge_ends(snap):
        """The edge the host snapped to, its ends in plan — or None."""
        edge = getattr(snap, "edge", None)
        ends = []
        for k in ("a", "b"):
            v = getattr(edge, k, None)
            v = getattr(v, "position", v)
            if not (callable(getattr(v, "x", None))
                    and callable(getattr(v, "y", None))):
                return None
            ends.append((v.x(), v.y()))
        return ends

    def _edge_side(self, snap, cands) -> bool:
        ends = self._edge_ends(snap)
        if ends is None:
            return False
        cands.side(ends[0], ends[1], "edge")
        return bool(cands.lines)

    def _ortho(self, snap) -> list:
        """The red / green lines that hold it: the last corner's (the
        host's axis reaches farther), the other corners placed."""
        anchor = self._anchor()
        axis = getattr(snap, "axis", None)
        out = []
        if anchor is not None and self.core_run:
            # (along red, y is the corner's; along green, x)
            out += [("x", list(anchor), "axis" if axis == "y" else "align"),
                    ("y", list(anchor), "axis" if axis == "x" else "align")]
        ends = {tuple(q) for q in self._line_up_with()}
        for q in self._align_sources():
            if anchor is None or q != anchor:
                k = "end" if tuple(q) in ends else "align"
                out += [("x", list(q), k), ("y", list(q), k)]
        return out

    def _line_up_with(self) -> list:
        """The level's own points the cursor lines up with, beside the
        corners placed (a wall: the other walls' ends)."""
        return []

    # -- the point -----------------------------------------------------------------
    def _core_cursor(self, ctx):
        """→ (the cursor's point on the plan, its pixel)."""
        from . import openingpull as OP
        scr = getattr(ctx, "screen", None)
        cur = OP.cursor_on_plane(self.viewport, ctx, self.z) \
            if scr is not None else None
        raw = [cur.x(), cur.y()] if cur is not None else plottools._xy(ctx)
        return raw, ((scr.x(), scr.y()) if scr is not None else
                     compat.to_pixel(self.viewport, raw[0], raw[1], self.z))

    def _near(self, ctx, snap, extra=()):
        """The nearest of everything that can hold the point (snapcore) →
        the point, or None. ``extra``: [Cands] beside the tool's own."""
        vp = self.viewport
        self._axis_hit = None
        try:
            raw, here = self._core_cursor(ctx)

            def to_px(x, y):
                return compat.to_pixel(vp, x, y, self.z)
            got = SN.solve(here, raw, to_px,
                           self._core_cands(snap) + list(extra),
                           self._ortho(snap),
                           SN.FACE_MIN_CENTRED if self.core_centred()
                           else SN.FACE_MIN_PX)
        except Exception:  # noqa: BLE001 — never in the way
            compat.log_error("snapcore")
            return None
        self._core_got = got
        if got is None:
            return None
        mine = got["kind"] in SN.ORTHO
        if mine and (getattr(snap, "kind", "") or "") == "on_edge" \
                and getattr(snap, "edge", None) is None:
            self._core_got = None
            return None                  # the host's edge, unread: it holds
        p = [round(got["p"][0], 4), round(got["p"][1], 4)]
        self._snap = snap
        self.diag = None
        ghost = got["kind"] in SN.GHOSTS
        self._ghost_hit = got["hit"] if ghost else None
        self._guide_hit = None if ghost else got["hit"]
        self._aligned = [(c, list(q)) for c, q in got["aligned"]]
        if got["owner"] is not None:
            self._axis_hit = got["owner"]
        if mine:                         # its free way: on the grid
            g = self._on_grid(p, SimpleNamespace(
                kind="axis",
                axis="x" if got["aligned"][0][0] == "y" else "y"))
            if g is not None:
                p = g
        return p

    #: what the engine answered last (its kind names the mark)
    _core_got = None

    def snap_name(self) -> str:
        """What holds the point, for the mark by the cursor ("": nothing)."""
        got = self._core_got
        if not got or not got.get("hit"):
            return ""
        from .i18n import tr
        return tr(NAMES.get((got["hit"], got["kind"]), ""))

    def _corner_nearer(self, ctx, snap, extra=()):
        """The host caught an edge's MIDDLE: a corner (or a guides' crossing)
        nearer the cursor than it holds instead → it, or None. (An open wall's
        face, its middle 5 cm from the corner of the wall below: the corner
        could not be clicked — 24/11/2026.)"""
        if (getattr(snap, "kind", "") or "") not in MIDDLES:
            return None
        from . import openingpull as OP
        scr = getattr(ctx, "screen", None)
        cur = OP.cursor_on_plane(self.viewport, ctx, self.z) \
            if scr is not None else None
        if cur is None:
            return None
        here = (scr.x(), scr.y())
        at = plottools._xy(ctx)
        mid = compat.to_pixel(self.viewport, at[0], at[1], self.z)
        p = self._near(OP.Unsnapped(ctx, cur), SimpleNamespace(
            kind="none", axis=None), extra)
        got = self._core_got
        if p is not None and mid and got and got.get("hit") == "cross" \
                and got["kind"] not in ("cross", "middle") \
                and not got["aligned"]:
            q = compat.to_pixel(self.viewport, p[0], p[1], self.z)
            if q and math.dist(here, q) + 0.5 < math.dist(here, mid):
                return p
        self._core_got = None            # the middle holds, as ever
        self._axis_hit = self._guide_hit = self._ghost_hit = None
        self._aligned = []
        self._snap = snap
        return None

    def _base_point(self, pick, ctx):
        """Nothing near: the tool's own rules — 45°, the grid, a guide's
        crossing — the ghost's corners already weighed."""
        keep = self.no_ghost_point
        self.no_ghost_point = True
        try:
            return pick(ctx)
        finally:
            self.no_ghost_point = keep

    # -- the host's snaps on a wall still thin on the screen -------------------------
    def _thin_wall_at(self, p):
        """(wall, its centre Seg) whose OUTLINE ``p`` is on, thinner on the
        screen than a centred wall lets its faces hold — or None."""
        from . import walls as W
        a = compat.to_pixel(self.viewport, p[0], p[1], self.z)
        b = compat.to_pixel(self.viewport, p[0] + 1.0, p[1], self.z)
        if not a or not b:
            return None
        scale = math.dist(a, b)
        for w in self.core_walls() + list(self.core_under()) + list(
                plottools.GHOST.get("walls") or ()):
            if w.get("kind", "line") != "line":
                continue
            try:
                seg = W.centre(w)
                h = float(w["t"]) / 2.0
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                continue
            if seg.L < 1e-6 or h * scale >= SN.FACE_MIN_CENTRED:
                continue
            f, d = seg.project(p)
            if abs(abs(d) - h) <= 1e-3 \
                    and -h - 1e-3 <= f * seg.L <= seg.L + h + 1e-3:
                return w, seg
        return None

    def _centred_ctx(self, ctx):
        """→ (ctx, [Cands]): for a centred wall, the host's snap on the face
        of a wall still thin on the screen lets go — its point is the
        cursor's (a face's MIDDLE: the centre line's middle)."""
        from . import openingpull as OP
        snap = getattr(ctx, "snap", None)
        kind = getattr(snap, "kind", "") or ""
        if kind in SOFT or kind in OP.KEEP_KINDS:
            return ctx, []
        at = plottools._xy(ctx)
        hit = self._thin_wall_at(at)
        if hit is None and kind == "on_edge":
            ends = self._edge_ends(snap)
            if ends is not None and self._thin_wall_at(ends[0]) is not None \
                    and self._thin_wall_at(ends[1]) is not None:
                hit = self._thin_wall_at(at)
        if hit is None:
            return ctx, []
        extra = SN.Cands()
        if kind == "midpoint":
            w, seg = hit
            extra.point(seg.at(seg.project(at)[0]), "middle", (w, seg))
        cur = OP.cursor_on_plane(self.viewport, ctx, self.z)
        if cur is None:
            cur = compat.vec(at[0], at[1], self.z)
        return OP.Unsnapped(ctx, cur), [extra]
