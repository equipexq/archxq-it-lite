# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""An ABO model made LIGHT for the project (PLANO_OBJETOS_ABO.md, O5).

IngeTrazo wears only a material's COLOUR picture (its glTF importer reads
``baseColorTexture``; normal, roughness and occlusion maps are never used)
and a textured document carries its pictures INSIDE the .igz. So the copy
that goes into the project keeps the colour picture at the quality he chose
(1K, 2K or as it came — most ABO models come in 4K) and the pictures nobody
uses become one pixel. The geometry is not touched: only the pictures and
where they sit in the file's binary.

QImage only (no widget): runs on a worker thread.
"""
from __future__ import annotations

import json
import os
import struct
import threading

_MAGIC = 0x46546C67           # «glTF»
_JSON = 0x4E4F534A
_BIN = 0x004E4942
#: a 1×1 grey PNG: what an unused picture becomes
_DOT = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63686868f80f0005840280539374360000000049454e44"
    "ae426082")


def read(path: str) -> tuple:
    """(gltf json, the binary chunk) of a .glb."""
    with open(path, "rb") as f:
        blob = f.read()
    magic, version, length = struct.unpack_from("<III", blob, 0)
    if magic != _MAGIC or version != 2:
        raise ValueError("not a glTF 2 binary")
    pos, js, binary = 12, None, b""
    while pos < min(length, len(blob)):
        n, kind = struct.unpack_from("<II", blob, pos)
        chunk = blob[pos + 8:pos + 8 + n]
        if kind == _JSON:
            js = json.loads(chunk.decode("utf-8"))
        elif kind == _BIN:
            binary = chunk
        pos += 8 + n
    if js is None:
        raise ValueError("no JSON chunk")
    return js, binary


def write(path: str, js: dict, binary: bytes) -> None:
    text = json.dumps(js, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    binary = bytes(binary) + b"\0" * (-len(binary) % 4)
    total = 12 + 8 + len(text) + (8 + len(binary) if binary else 0)
    part = f"{path}.{os.getpid()}.{threading.get_ident()}.part"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(part, "wb") as f:
        f.write(struct.pack("<III", _MAGIC, 2, total))
        f.write(struct.pack("<II", len(text), _JSON))
        f.write(text)
        if binary:
            f.write(struct.pack("<II", len(binary), _BIN))
            f.write(binary)
    os.replace(part, path)


def colour_images(js: dict) -> set:
    """The pictures a material wears as its colour — the only ones
    IngeTrazo draws."""
    textures = js.get("textures") or []
    out = set()
    for mat in js.get("materials") or ():
        sg = (mat.get("extensions") or {}).get(
            "KHR_materials_pbrSpecularGlossiness")
        info = (sg or {}).get("diffuseTexture") if sg is not None else \
            (mat.get("pbrMetallicRoughness") or {}).get("baseColorTexture")
        if info and 0 <= info.get("index", -1) < len(textures):
            src = textures[info["index"]].get("source")
            if src is not None:
                out.add(src)
    return out


def shrink(blob: bytes, max_px: int | None) -> tuple:
    """(picture bytes, mime type) with its longest side ≤ ``max_px`` (None:
    as it came). A picture with transparency stays a PNG; the rest JPEG."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage
    png = blob[:4] == b"\x89PNG"
    mime = "image/png" if png else "image/jpeg"
    if max_px is None:
        return blob, mime
    img = QImage.fromData(blob)
    if img.isNull() or max(img.width(), img.height()) <= max_px:
        return blob, mime
    img = img.scaled(max_px, max_px, Qt.KeepAspectRatio,
                     Qt.SmoothTransformation)
    keep_png = png and img.hasAlphaChannel()
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    if keep_png:
        img.save(buf, "PNG")
    else:
        img.convertToFormat(QImage.Format_RGB888).save(buf, "JPG", 90)
    buf.close()
    return bytes(ba), ("image/png" if keep_png else "image/jpeg")


def make_light(src: str, dst: str, max_px: int | None, stop=None) -> dict:
    """``src`` (as ABO gives it) → ``dst``: the colour pictures at
    ``max_px``, the others one pixel. Returns {"before", "after"} bytes."""
    js, binary = read(src)
    views = js.get("bufferViews") or []
    blobs = []
    for v in views:
        if v.get("buffer", 0) != 0:
            raise ValueError("more than one buffer")
        off = v.get("byteOffset", 0)
        blobs.append(binary[off:off + v["byteLength"]])
    keep = colour_images(js)
    for i, img in enumerate(js.get("images") or ()):
        if stop is not None and stop():
            from .abo import Stopped
            raise Stopped()
        k = img.get("bufferView")
        if k is None:
            continue                       # (ABO's are all inside the file)
        if i in keep:
            blobs[k], img["mimeType"] = shrink(blobs[k], max_px)
        else:
            blobs[k], img["mimeType"] = _DOT, "image/png"
    out = bytearray()
    for v, b in zip(views, blobs):
        out += b"\0" * (-len(out) % 4)
        v["byteOffset"] = len(out)
        v["byteLength"] = len(b)
        out += b
    if js.get("buffers"):
        js["buffers"][0]["byteLength"] = len(out)
        js["buffers"][0].pop("uri", None)
    write(dst, js, bytes(out))
    return {"before": os.path.getsize(src), "after": os.path.getsize(dst)}
