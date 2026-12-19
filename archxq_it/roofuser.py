# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR ROOF PROFILES (PLANO_TELHADOS_2 R3, lot 2 — 06/12/2026): «Save as
roof profile», as «Save as wall type» — a profile roof's section, bays,
coverings, ends and arcs kept in your library (every project, this
computer), a card under the roofs' «Your types». Picked: the next roofs
and the selected ones take it — a copy, nothing tied to it (deleting it
leaves the roofs as they are).

A profile: {"id", "name", "prof", "rep", "pcov"?, "pend"?, "pbend"?}."""
from __future__ import annotations

import uuid

from . import roofprofile as RPF

LIB_KEY = "archxq_it/roof_profiles"
KEYS = ("prof", "rep", "pcov", "pend", "pbend")


def _clean(t) -> dict | None:
    if not isinstance(t, dict) or not t.get("id"):
        return None
    got = RPF.clean(dict(t, kind=RPF.KIND))
    got.pop("pax", None)
    return {"id": str(t["id"]), "name": str(t.get("name") or "Profile")[:60],
            **{k: got[k] for k in KEYS if k in got}}


def lib_load() -> list:
    try:
        import json
        from PySide6.QtCore import QSettings
        raw = QSettings().value(LIB_KEY, "")
        got = [_clean(t) for t in (json.loads(raw) if raw else [])]
        return [t for t in got if t is not None]
    except Exception:  # noqa: BLE001 — none kept: the roofs still work
        return []


def lib_save(types: list) -> None:
    try:
        import json
        from PySide6.QtCore import QSettings
        QSettings().setValue(LIB_KEY, json.dumps(types))
    except Exception:  # noqa: BLE001
        pass


def add(name: str, rec: dict) -> dict:
    """The profile of ``rec`` (a profile roof's record) kept as ``name``."""
    t = _clean(dict({k: rec.get(k) for k in KEYS},
                    id=uuid.uuid4().hex[:8], name=name))
    lib_save(lib_load() + [t])
    return t


def get(tid: str) -> dict | None:
    return next((t for t in lib_load() if t["id"] == tid), None)


def changes(t: dict) -> dict:
    """What a roof takes when the card is picked: a profile roof of it —
    what it does not have, cleared (never the last one's)."""
    return {"kind": RPF.KIND, "prof": [list(p) for p in t["prof"]],
            "rep": t.get("rep", 1), "pcov": t.get("pcov"),
            "pend": t.get("pend"), "pbend": t.get("pbend")}


def renamed(tid: str, name: str) -> None:
    lib_save([dict(t, name=name[:60]) if t["id"] == tid else t
              for t in lib_load()])


def deleted(tid: str) -> None:
    lib_save([t for t in lib_load() if t["id"] != tid])
