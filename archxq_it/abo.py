# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The OBJECTS: furniture and interiors of the Amazon Berkeley Objects (ABO),
CC BY 4.0 — credit «Amazon.com» (PLANO_OBJETOS_ABO.md, his go 02/12/2026).

Only the short list ships (abo_catalog.json, made by make_abo_catalog.py);
pictures and models come when asked for and stay in the user's own folder
(``root()``: chosen by him, ~/.archxq/objects by default). No Qt here: this
runs on worker threads too; every download reports its progress and can be
stopped.

An item is the catalogue's row (``F_*`` below). A path NEVER comes from a
project file: only from the catalogue that ships with ArchXQ, checked here.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import unicodedata
import urllib.request

from . import updater

F_ID, F_FAM, F_NAME, F_PT, F_DE, F_BRAND, F_W, F_D, F_H, F_FACES, \
    F_MODEL, F_IMAGE, F_COLOUR, F_MB, F_CAT, F_ROOM, F_TYPE = range(17)

QUALITIES = ("1k", "2k", "4k")
DEFAULT_QUALITY = "2k"
#: the longest side of the colour picture, by quality (None: as it came)
QUALITY_PX = {"1k": 1024, "2k": 2048, "4k": None}
PER_PAGE = (12, 24, 48, 96)
SORTS = ("name", "size", "weight")
HEAVY_MB = 50.0                   # a card says «heavy» from here
MAX_DOWNLOAD = 400 * 1024 * 1024  # the biggest model is 329 MB
_ID = re.compile(r"^[A-Z0-9]{6,20}$")
#: «A/B002CM3J2A.glb» (a model), «f5/f5a6348a.jpg» (a picture)
_REL = re.compile(r"^[0-9A-Za-z]{1,2}/[A-Za-z0-9_\-]{1,40}\.(glb|jpg)$")
_DATA = None
_CTX = None
_ROOT = None
_LOCK = threading.Lock()


# ---- where everything is kept ---------------------------------------------------------
def default_root() -> str:
    return os.path.join(os.path.expanduser("~"), ".archxq", "objects")


def root() -> str:
    """His folder for the objects (Settings / the window's «Folder…»)."""
    return os.environ.get("ARCHXQ_OBJECTS_DIR") or _ROOT or default_root()


def set_root(path: str | None) -> None:
    global _ROOT
    _ROOT = os.path.abspath(path) if path else None


def thumb_path(item) -> str:
    return os.path.join(root(), "thumbs", item[F_ID] + ".jpg")


def model_path(item) -> str:
    """The model as ABO gives it (all its textures, as they came)."""
    return os.path.join(root(), "models", item[F_ID] + ".glb")


def ready_path(item, quality: str) -> str:
    """The model made light for the project: its colour picture at the
    quality chosen, the pictures IngeTrazo does not use left out."""
    return os.path.join(root(), "ready", f"{item[F_ID]}_{quality}.glb")


# ---- the list -----------------------------------------------------------------------
def data() -> dict:
    global _DATA
    if _DATA is None:
        try:
            with open(os.path.join(os.path.dirname(__file__),
                                   "abo_catalog.json"), encoding="utf-8") as f:
                _DATA = json.load(f)
        except (OSError, ValueError):
            _DATA = {"families": [], "categories": [], "items": []}
        cats = _DATA.get("categories") or []
        rooms = _DATA.get("rooms") or []
        types = _DATA.get("types") or []

        def pick(lst, i):
            return lst[i] if isinstance(i, int) and 0 <= i < len(lst) else ""
        for it in _DATA["items"]:            # (searched often: once here)
            words = [pick(cats, it[F_CAT]) if len(it) > F_CAT else "",
                     pick(rooms, it[F_ROOM]) if len(it) > F_ROOM else "",
                     pick(pick(types, it[F_FAM]) or [], it[F_TYPE])
                     if len(it) > F_TYPE else ""]
            it.append(_fold(" ".join(str(it[k]) for k in (
                F_ID, F_NAME, F_PT, F_DE, F_BRAND, F_COLOUR))
                + " " + " ".join(words)))
    return _DATA


def items() -> list:
    return data()["items"]


def families() -> list:
    return data()["families"]


def categories() -> list:
    """Amazon's own store categories, made clean (abo_categories.py, his
    call 03/12/2026): «Furniture», «Home Décor», «Lighting & Ceiling Fans»…"""
    return data().get("categories") or []


def rooms() -> list:
    """Where an object goes (his call 03/12/2026): «Living room»…
    «Any room» last."""
    return data().get("rooms") or []


def types(family: int) -> list:
    """A family's types: Sofas → Sectionals, Loveseats…"""
    got = data().get("types") or []
    return got[family] if 0 <= family < len(got) else []


def by_id(oid: str):
    if not isinstance(oid, str) or not _ID.match(oid):
        return None
    for it in items():
        if it[F_ID] == oid:
            return it
    return None


def credit() -> str:
    d = data()
    return (f"Models: Amazon Berkeley Objects — {d.get('credit', 'Amazon.com')}"
            f", {d.get('license', 'CC BY 4.0')}")


def name_of(item, lang: str = "en") -> str:
    if lang.startswith("pt") and item[F_PT]:
        return item[F_PT]
    if lang.startswith("de") and item[F_DE]:
        return item[F_DE]
    return item[F_NAME]


def size_text(item) -> str:
    return f"{item[F_W]:.2f} × {item[F_D]:.2f} × {item[F_H]:.2f} m"


def heavy(item) -> bool:
    return float(item[F_MB] or 0) >= HEAVY_MB


def _fold(s: str) -> str:
    """Lower case, no accents: «cadeira» finds «Cadeira», «lampada» finds
    «Lâmpada»."""
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def query(text: str = "", family: int | None = None, favs: set | None = None,
          sort: str = "name", lang: str = "en",
          category: int | None = None, room: int | None = None,
          kind: int | None = None) -> list:
    """The items that answer: every word of ``text`` somewhere in the names
    (EN/PT/DE), the code, the line or the colour; ``family`` (an index) or
    all; only ``favs`` when given."""
    words = _fold(text or "").split()
    out = []
    for it in items():
        if family is not None and it[F_FAM] != family:
            continue
        if category is not None and it[F_CAT] != category:
            continue
        if room is not None and it[F_ROOM] != room:
            continue
        if kind is not None and it[F_TYPE] != kind:
            continue
        if favs is not None and it[F_ID] not in favs:
            continue
        if words and not all(w in it[-1] for w in words):
            continue
        out.append(it)
    if sort == "size":
        out.sort(key=lambda it: -(it[F_W] * it[F_D] * max(it[F_H], 0.01)))
    elif sort == "weight":
        out.sort(key=lambda it: float(it[F_MB] or 0))
    elif sort != "none":                     # («none»: only counted)
        out.sort(key=lambda it: _fold(name_of(it, lang)))
    return out


def pages(n: int, per: int) -> int:
    return max(1, -(-n // max(per, 1)))


def page(found: list, number: int, per: int) -> list:
    """Page ``number`` (from 1) of ``found``."""
    number = min(max(number, 1), pages(len(found), per))
    return found[(number - 1) * per:number * per]


# ---- favourites (kept in his folder: they go where the objects go) -------------------
def _fav_file() -> str:
    return os.path.join(root(), "favourites.json")


def favourites() -> set:
    try:
        with open(_fav_file(), encoding="utf-8") as f:
            got = json.load(f)
        return {x for x in got if isinstance(x, str) and _ID.match(x)}
    except (OSError, ValueError, TypeError):
        return set()


def set_favourite(oid: str, on: bool) -> set:
    favs = favourites()
    if on and _ID.match(oid or ""):
        favs.add(oid)
    else:
        favs.discard(oid)
    os.makedirs(root(), exist_ok=True)
    _write_atomic(_fav_file(), json.dumps(sorted(favs)).encode("utf-8"))
    return favs


# ---- the network --------------------------------------------------------------------
class Stopped(Exception):
    """The user stopped the download."""


def _url(base_key: str, rel: str) -> str:
    if not _REL.match(rel or ""):
        raise OSError("unexpected path")
    return data()[base_key] + rel


def _write_atomic(path: str, blob: bytes) -> None:
    part = f"{path}.{os.getpid()}.{threading.get_ident()}.part"
    with open(part, "wb") as f:
        f.write(blob)
    os.replace(part, path)


def download(url: str, path: str, progress=None, stop=None,
             timeout: float = 60.0) -> str:
    """``url`` to ``path`` (written whole or not at all). ``progress(got,
    total)`` in bytes; ``stop()`` True stops it (raises Stopped)."""
    global _CTX
    if not url.startswith("https://amazon-berkeley-objects.s3.amazonaws.com/"):
        raise OSError("unexpected host")
    if _CTX is None:
        _CTX = updater._ctx()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(url, headers={
        "User-Agent": f"ArchXQ-IT/{updater.current()} (+https://xq.com.br)"})
    part = f"{path}.{os.getpid()}.{threading.get_ident()}.part"
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r, \
                open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                if stop is not None and stop():
                    raise Stopped()
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                got += len(chunk)
                if got > MAX_DOWNLOAD:
                    raise OSError("too large")
                f.write(chunk)
                if progress is not None:
                    progress(got, total)
        if total and got != total:
            raise OSError("cut off")
        os.replace(part, path)
        return path
    finally:
        if os.path.exists(part):
            try:
                os.remove(part)
            except OSError:
                pass


def has_thumb(item) -> bool:
    return os.path.isfile(thumb_path(item))


def fetch_thumb(item, stop=None) -> str | None:
    """The item's picture on this computer, brought when missing. None: the
    item has no picture."""
    if not item[F_IMAGE]:
        return None
    path = thumb_path(item)
    if not os.path.isfile(path):
        download(_url("images", item[F_IMAGE]), path, stop=stop, timeout=30.0)
    return path


def thumbs_missing() -> list:
    return [it for it in items() if it[F_IMAGE] and not has_thumb(it)]


def fetch_all_thumbs(progress=None, stop=None, workers: int = 8) -> tuple:
    """Every picture not here yet — the first-time download (~64 MB),
    resumed where it stopped. ``progress(done, total)``. Returns (brought,
    failed)."""
    from concurrent.futures import ThreadPoolExecutor
    todo = thumbs_missing()
    total, done, failed = len(todo), [0], [0]

    def one(it):
        if stop is not None and stop():
            return
        try:
            fetch_thumb(it, stop)
        except Stopped:
            return
        except OSError:
            with _LOCK:
                failed[0] += 1
        with _LOCK:
            done[0] += 1
            n = done[0]
        if progress is not None:
            progress(n, total)

    with ThreadPoolExecutor(workers, thread_name_prefix="axq-abothumbs") as p:
        list(p.map(one, todo))
    return done[0] - failed[0], failed[0]


def has_model(item) -> bool:
    return os.path.isfile(model_path(item))


def fetch_model(item, progress=None, stop=None) -> str:
    """The model as ABO gives it, brought when missing (kept: changing the
    quality later never brings it again)."""
    path = model_path(item)
    if not os.path.isfile(path):
        download(_url("models", item[F_MODEL]), path, progress, stop,
                 timeout=120.0)
    return path


# ---- his folder: space used, moved, cleaned ------------------------------------------
def used() -> dict:
    """Bytes kept, by kind: thumbs, models, ready."""
    out = {}
    for kind in ("thumbs", "models", "ready"):
        n = 0
        d = os.path.join(root(), kind)
        try:
            for e in os.scandir(d):
                if e.is_file():
                    n += e.stat().st_size
        except OSError:
            pass
        out[kind] = n
    return out


def move_to(new_root: str, progress=None) -> str:
    """Everything kept moves to ``new_root``, which becomes the folder."""
    old = root()
    new_root = os.path.abspath(new_root)
    if os.path.normcase(old) == os.path.normcase(new_root):
        return new_root
    os.makedirs(new_root, exist_ok=True)
    names = []
    for kind in ("thumbs", "models", "ready"):
        d = os.path.join(old, kind)
        if os.path.isdir(d):
            names += [(kind, e.name) for e in os.scandir(d) if e.is_file()]
    total = len(names)
    for i, (kind, name) in enumerate(names, 1):
        dst = os.path.join(new_root, kind, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):
            shutil.move(os.path.join(old, kind, name), dst)
        if progress is not None:
            progress(i, total)
    fav = os.path.join(old, "favourites.json")
    if os.path.isfile(fav) and not os.path.exists(
            os.path.join(new_root, "favourites.json")):
        shutil.move(fav, os.path.join(new_root, "favourites.json"))
    set_root(new_root)
    return new_root


def clear_models() -> int:
    """The models (as they came and made light) go; the pictures and the
    favourites stay. Returns the bytes freed."""
    freed = 0
    for kind in ("models", "ready"):
        d = os.path.join(root(), kind)
        try:
            for e in list(os.scandir(d)):
                if e.is_file():
                    freed += e.stat().st_size
                    os.remove(e.path)
        except OSError:
            pass
    return freed
