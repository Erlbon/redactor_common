"""
redactor_common/core/image_avif.py

The XMP packet inside an AVIF picture, for image_meta. AVIF is a HEIF file:
boxes, of which `meta` lists the items (the picture, its thumbnail, Exif, XMP)
and says where in the file the bytes of each are.

Writing: the packet goes into an `mdat` box of its own at the end of the file,
and the list in `meta` points at it. `meta` then gets another length, so every
place in the file it mentions is moved along, also those in an animation's
`moov`. An older packet somewhere between the picture data is blanked. The
picture data itself is never touched; `signature()` is what image_meta
compares before and after.
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass, field, replace

from redactor_common.core.image_error import ImageMetaError

XMP_TYPE = b"application/rdf+xml"
_BRANDS = (b"avif", b"avis")
# Boxes that hold places in the file in ways that are not moved along here: then the file is left alone.
_FIXED_PLACES = (b"moof", b"mfra", b"sidx", b"ssix")
_INSIDE_MOOV = (b"trak", b"mdia", b"minf", b"stbl")


def is_avif(data: bytes) -> bool:
    if data[4:8] != b"ftyp" or len(data) < 16:
        return False
    end = struct.unpack(">I", data[:4])[0]
    brands = data[8:12] + data[16 : min(end, 4096)]
    return any(brands[i : i + 4] in _BRANDS for i in range(0, len(brands), 4))


def _damaged(why: str) -> ImageMetaError:
    return ImageMetaError(f"Damaged AVIF: {why}.")


@dataclass
class _Box:
    kind: bytes
    start: int
    body: int  # where its contents start
    end: int


def _boxes(data: bytes, pos: int, end: int) -> list[_Box]:
    out = []
    while pos < end:
        if pos + 8 > end:
            raise _damaged("a box is cut short")
        size, kind, body = struct.unpack(">I", data[pos : pos + 4])[0], data[pos + 4 : pos + 8], pos + 8
        if size == 1:
            if pos + 16 > end:
                raise _damaged("a box is cut short")
            size, body = struct.unpack(">Q", data[pos + 8 : pos + 16])[0], pos + 16
        elif size == 0:  # to the end of the file
            size = end - pos
        if size < body - pos or pos + size > end:
            raise _damaged("a box has a wrong length")
        out.append(_Box(kind, pos, body, pos + size))
        pos += size
    return out


def _box(kind: bytes, body: bytes) -> bytes:
    if len(body) + 8 >= 1 << 32:
        raise ImageMetaError("This AVIF is too large to edit.")
    return struct.pack(">I", len(body) + 8) + kind + body


class _Reader:
    def __init__(self, data: bytes, pos: int, end: int):
        self.data, self.pos, self.end = data, pos, end

    def number(self, size: int) -> int:
        if self.pos + size > self.end:
            raise _damaged("a list is cut short")
        self.pos += size
        return int.from_bytes(self.data[self.pos - size : self.pos], "big")

    def text(self) -> bytes:
        at = self.data.find(b"\x00", self.pos, self.end)
        at = self.end if at < 0 else at
        out, self.pos = self.data[self.pos : at], min(at + 1, self.end)
        return out


@dataclass
class _Place:
    """Where the bytes of one item are (an entry of iloc)."""

    item: int
    method: int  # 0: in the file, 1: in `idat`, 2: in another item
    source: int
    base: int
    parts: list[tuple[int, int, int]] = field(default_factory=list)  # index, offset, length


@dataclass
class _Meta:
    box: _Box
    head: bytes  # version and flags
    children: list[_Box]
    primary: int
    places: list[_Place]
    place_version: int
    infos: dict[int, tuple[bytes, bytes]]  # item: (its type, its content type)
    info_raw: list[tuple[int, bytes]]  # item, the whole infe box
    info_version: bytes
    refs_version: bytes
    refs: list[tuple[bytes, int, list[int]]]  # kind, from, to

    def child(self, kind: bytes) -> _Box | None:
        return next((b for b in self.children if b.kind == kind), None)


def _one(boxes: list[_Box], kind: bytes) -> _Box:
    found = [b for b in boxes if b.kind == kind]
    if len(found) != 1:
        raise _damaged(f"{len(found) or 'no'} {kind.decode()} boxes")
    return found[0]


def _read(data: bytes) -> tuple[list[_Box], _Meta]:
    top = _boxes(data, 0, len(data))
    box = _one(top, b"meta")
    children = _boxes(data, box.body + 4, box.end)

    b = _one(children, b"pitm")
    r = _Reader(data, b.body, b.end)
    version = r.number(4) >> 24
    primary = r.number(4 if version else 2)

    b = _one(children, b"iloc")
    r = _Reader(data, b.body, b.end)
    version = r.number(4) >> 24
    if version > 2:
        raise ImageMetaError("This kind of AVIF cannot be edited.")
    sizes = r.number(2)
    offset, length, base, index = sizes >> 12, sizes >> 8 & 15, sizes >> 4 & 15, sizes & 15 if version else 0
    if {offset, length, base, index} - {0, 4, 8}:
        raise _damaged("the list of places is wrong")
    places = []
    for _ in range(r.number(4 if version == 2 else 2)):
        item = r.number(4 if version == 2 else 2)
        method = r.number(2) & 15 if version else 0
        p = _Place(item, method, r.number(2), r.number(base))
        for _ in range(r.number(2)):
            p.parts.append((r.number(index), r.number(offset), r.number(length)))
        places.append(p)
    place_version = version

    b = _one(children, b"iinf")
    info_version = data[b.body : b.body + 4]
    r = _Reader(data, b.body, b.end)
    version = r.number(4) >> 24
    count = r.number(4 if version else 2)
    infos, info_raw = {}, []
    for e in _boxes(data, r.pos, b.end):
        if e.kind != b"infe":
            raise _damaged("the list of items is wrong")
        r = _Reader(data, e.body, e.end)
        version = r.number(4) >> 24
        item = r.number(4 if version == 3 else 2)
        r.number(2)
        kind = r.number(4).to_bytes(4, "big") if version >= 2 else b"mime"
        r.text()
        infos[item] = kind, r.text() if kind == b"mime" else b""
        info_raw.append((item, data[e.start : e.end]))
    if count != len(info_raw) or len(infos) != count:
        raise _damaged("the list of items is wrong")

    refs, refs_version = [], b"\x00\x00\x00\x00"
    b = next((c for c in children if c.kind == b"iref"), None)
    if b:
        refs_version = data[b.body : b.body + 4]
        wide = 4 if refs_version[0] else 2
        for e in _boxes(data, b.body + 4, b.end):
            r = _Reader(data, e.body, e.end)
            source = r.number(wide)
            refs.append((e.kind, source, [r.number(wide) for _ in range(r.number(2))]))
    return top, _Meta(
        box, data[box.body : box.body + 4], children, primary, places, place_version, infos, info_raw, info_version, refs_version, refs
    )


def _xmp_item(meta: _Meta) -> int | None:
    found = [i for i, (kind, content) in meta.infos.items() if kind == b"mime" and content == XMP_TYPE]
    about = {source for kind, source, to in meta.refs if kind == b"cdsc" and meta.primary in to}
    return next((i for i in found if i in about), found[0] if found else None)


def _ranges(data: bytes, meta: _Meta, item: int) -> list[tuple[int, int]]:
    """[(start, end)] in the file of an item's bytes"""
    place = next((p for p in meta.places if p.item == item), None)
    if place is None:
        return []
    shift, limit = place.base, len(data)
    if place.method == 1:
        idat = meta.child(b"idat")
        if idat is None:
            raise _damaged("an item has no data")
        shift, limit = shift + idat.body, idat.end
    elif place.method or place.source:
        raise ImageMetaError("The metadata of this AVIF is stored in a way that cannot be read.")
    out = []
    for _, offset, length in place.parts:
        start = shift + offset
        end = start + length if length else limit
        if end > limit or start > end:
            raise _damaged("an item lies outside the file")
        out.append((start, end))
    return out


def _item(data: bytes, meta: _Meta, item: int) -> bytes:
    return b"".join(data[a:b] for a, b in _ranges(data, meta, item))


def get_xmp(data: bytes) -> bytes | None:
    meta = _read(data)[1]
    item = _xmp_item(meta)
    return (_item(data, meta, item).strip(b"\x00") or None) if item is not None else None


def get_exif(data: bytes) -> bytes | None:
    meta = _read(data)[1]
    item = next((i for i, (kind, _) in meta.infos.items() if kind == b"Exif"), None)
    if item is None:
        return None
    blob = _item(data, meta, item)
    if len(blob) < 12:
        return None
    return blob[4 + struct.unpack(">I", blob[:4])[0] :] or None


def size(data: bytes) -> tuple[int, int]:
    """Width and height as shown: AVIF has its own turn mark, which every program obeys, so unlike a JPEG the picture is never
    handed out lying on its side."""
    meta = _read(data)[1]
    props = _boxes(data, *_span(_one(meta.children, b"iprp")))
    listed = _boxes(data, *_span(_one(props, b"ipco")))
    mine: list[_Box] = []
    for b in (b for b in props if b.kind == b"ipma"):
        r = _Reader(data, b.body, b.end)
        head = r.number(4)
        for _ in range(r.number(4)):
            item = r.number(4 if head >> 24 else 2)
            for _ in range(r.number(1)):
                at = r.number(2) & 0x7FFF if head & 1 else r.number(1) & 0x7F
                if item == meta.primary and 0 < at <= len(listed):
                    mine.append(listed[at - 1])
    shape = next((b for b in mine if b.kind == b"ispe"), None)
    if shape is None or shape.end - shape.body < 12:
        raise _damaged("no image size")
    width, height = struct.unpack(">II", data[shape.body + 4 : shape.body + 12])
    turn = next((b for b in mine if b.kind == b"irot"), None)
    return (height, width) if turn and data[turn.body] & 1 else (width, height)


def _span(box: _Box) -> tuple[int, int]:
    return box.body, box.end


def _blank(data: bytes, meta: _Meta, item: int) -> bytes:
    """Zeroes the bytes of an item, unless another item uses them too."""
    others = [r for p in meta.places if p.item != item and p.method < 2 for r in _ranges(data, meta, p.item)]
    out = bytearray(data)
    for a, b in _ranges(data, meta, item):
        if not any(a < d and c < b for c, d in others):
            out[a:b] = bytes(b - a)
    return bytes(out)


def _own_box(data: bytes, top: list[_Box], meta: _Meta, item: int | None) -> _Box | None:
    """The last box of the file when it holds the XMP and nothing else: it can go as a whole."""
    last = top[-1]
    if item is None or last.kind != b"mdat" or _ranges(data, meta, item) != [(last.body, last.end)]:
        return None
    others = [r for p in meta.places if p.item != item and p.method < 2 for r in _ranges(data, meta, p.item)]
    return None if any(a < last.end and last.start < b for a, b in others) else last


def _moved(places: list[_Place], after: int, by: int) -> list[_Place]:
    """The places in the file, now that everything from `after` on lies `by` bytes further."""
    out = []
    for p in places:
        starts = [p.base + offset for _, offset, _ in p.parts]
        if p.method or p.source or not starts or all(s < after for s in starts):
            out.append(p)
        elif p.base and all(s >= after for s in starts):
            out.append(replace(p, base=p.base + by))
        else:
            out.append(replace(p, parts=[(i, o + by if p.base + o >= after else o, n) for i, o, n in p.parts]))
    return out


def _iloc(places: list[_Place], version: int) -> bytes:
    numbers = [n for p in places for _, o, c in p.parts for n in (o, c)]
    wide = 8 if any(n >= 1 << 32 for n in numbers) else 4
    base = 0 if not any(p.base for p in places) else 8 if any(p.base >= 1 << 32 for p in places) else 4
    index = 4 if version and any(i for p in places for i, _, _ in p.parts) else 0
    many = 4 if version == 2 else 2
    out = bytes([version, 0, 0, 0, wide << 4 | wide, base << 4 | index]) + len(places).to_bytes(many, "big")
    for p in places:
        out += p.item.to_bytes(many, "big")
        if version:
            out += p.method.to_bytes(2, "big")
        out += p.source.to_bytes(2, "big") + p.base.to_bytes(base, "big") + len(p.parts).to_bytes(2, "big")
        for i, offset, length in p.parts:
            out += i.to_bytes(index, "big") + offset.to_bytes(wide, "big") + length.to_bytes(wide, "big")
    return _box(b"iloc", out)


def _iinf(meta: _Meta, raw: list[bytes]) -> bytes:
    return _box(b"iinf", meta.info_version + len(raw).to_bytes(4 if meta.info_version[0] else 2, "big") + b"".join(raw))


def _iref(meta: _Meta, refs: list[tuple[bytes, int, list[int]]]) -> bytes:
    wide, out = 4 if meta.refs_version[0] else 2, meta.refs_version
    for kind, source, to in refs:
        out += _box(kind, source.to_bytes(wide, "big") + len(to).to_bytes(2, "big") + b"".join(t.to_bytes(wide, "big") for t in to))
    return _box(b"iref", out) if refs else b""


def _chunk_lists(data: bytes, start: int, end: int) -> list[_Box]:
    """The lists of places (stco, co64) in an animation's moov"""
    out = []
    for b in _boxes(data, start, end):
        if b.kind in (b"stco", b"co64"):
            out.append(b)
        elif b.kind in _INSIDE_MOOV:
            out += _chunk_lists(data, b.body, b.end)
        elif b.kind in (b"saio", b"mvex"):
            raise ImageMetaError("This kind of animated AVIF cannot be edited.")
    return out


def _chunks(data: bytes, b: _Box) -> tuple[int, int, list[int]]:
    """(where the numbers start, how wide, the numbers)"""
    wide = 4 if b.kind == b"stco" else 8
    r = _Reader(data, b.body + 4, b.end)
    count = r.number(4)
    return r.pos, wide, [r.number(wide) for _ in range(count)]


def set_xmp(data: bytes, packet: bytes | None) -> bytes:
    top, meta = _read(data)
    if any(b.kind in _FIXED_PLACES for b in top):
        raise ImageMetaError("This kind of animated AVIF cannot be edited.")
    item = _xmp_item(meta)
    if item is None and packet is None:
        return data
    own = _own_box(data, top, meta, item)
    if own:
        data = data[: own.start]
    elif item is not None:
        data = _blank(data, meta, item)
    if not own and struct.unpack(">I", data[top[-1].start : top[-1].start + 4])[0] == 0:
        last = top[-1]  # "to the end of the file" no longer holds once something follows
        if last.end - last.start >= 1 << 32:
            raise ImageMetaError("This AVIF is too large to edit.")
        data = data[: last.start] + struct.pack(">I", last.end - last.start) + data[last.start + 4 :]

    raw, refs, places = list(meta.info_raw), list(meta.refs), [p for p in meta.places if p.item != item]
    if packet is None:
        raw = [(i, b) for i, b in raw if i != item]
        refs = [(k, s, [t for t in to if t != item]) for k, s, to in refs if s != item]
        refs = [r for r in refs if r[2]]
    elif item is None:
        item = max([meta.primary, *meta.infos, *(p.item for p in meta.places)]) + 1
        if item > 0xFFFF:
            raise ImageMetaError("This AVIF cannot hold another item.")
        raw.append((item, _box(b"infe", b"\x02\x00\x00\x00" + struct.pack(">HH", item, 0) + b"mime\x00" + XMP_TYPE + b"\x00")))
        refs.append((b"cdsc", item, [meta.primary]))

    def build(places: list[_Place]) -> bytes:
        out = meta.head
        new = {b"iloc": _iloc(places, meta.place_version), b"iinf": _iinf(meta, [b for _, b in raw]), b"iref": _iref(meta, refs)}
        for b in meta.children:
            out += new.get(b.kind, data[b.start : b.end])
            if b.kind == b"iinf" and not meta.child(b"iref"):
                out += new[b"iref"]
        return _box(b"meta", out)

    def with_xmp(places: list[_Place], at: int) -> list[_Place]:
        if packet is None:
            return places
        mine = _Place(item, 0, 0, 0, [(0, at, len(packet))])
        return sorted([*places, mine], key=lambda p: order.get(p.item, len(order)))

    order = {p.item: n for n, p in enumerate(meta.places)}
    by = 0
    for _ in range(4):  # the length of meta depends on the places, and the places on its length
        block = build(with_xmp(_moved(places, meta.box.end, by), len(data) + by + 8))
        if len(block) - (meta.box.end - meta.box.start) == by:
            break
        by = len(block) - (meta.box.end - meta.box.start)
    else:
        raise ImageMetaError("This AVIF cannot be edited.")

    fixed = bytearray(data)
    for b in top:
        if b.kind == b"moov":
            for chunks in _chunk_lists(data, b.body, b.end):
                pos, wide, numbers = _chunks(data, chunks)
                for n in numbers:
                    n = n + by if n >= meta.box.end else n
                    if n >= 1 << 8 * wide:
                        raise ImageMetaError("This AVIF is too large to edit.")
                    fixed[pos : pos + wide] = n.to_bytes(wide, "big")
                    pos += wide
    new = bytes(fixed[: meta.box.start]) + block + bytes(fixed[meta.box.end :])
    return new if packet is None else new + _box(b"mdat", packet)


def _digest(data) -> str:
    return hashlib.sha256(data).hexdigest()


def signature(data: bytes) -> bytes:
    """Everything except the XMP, with each place in the file told as "so far into box number so and so": the same before and
    after a write, however far things moved."""
    top, meta = _read(data)
    item = _xmp_item(meta)
    own = _own_box(data, top, meta, item)
    if item is not None:
        data = _blank(data, meta, item)
    boxes = [b for b in top if b is not own]

    def where(at: int) -> tuple[int, int]:
        n = next((n for n, b in enumerate(boxes) if b.start <= at < b.end), -1)
        return n, at - boxes[n].body if n >= 0 else at

    out: list = []
    for b in boxes:
        if b is meta.box:
            out.append([(c.kind, _digest(data[c.body : c.end])) for c in meta.children if c.kind not in (b"iloc", b"iinf", b"iref")])
            out.append([r for i, r in meta.info_raw if i != item])
            left = [(k, s, [t for t in to if t != item]) for k, s, to in meta.refs if s != item]
            out.append([r for r in left if r[2]])
            for p in meta.places:
                if p.item != item:
                    parts = [(i, where(p.base + o) if not (p.method or p.source) else p.base + o, n) for i, o, n in p.parts]
                    out.append((p.item, p.method, p.source, parts))
        elif b.kind == b"moov":
            body = bytearray(data[b.body : b.end])
            for chunks in _chunk_lists(data, b.body, b.end):
                pos, wide, numbers = _chunks(data, chunks)
                body[pos - b.body : pos - b.body + wide * len(numbers)] = bytes(wide * len(numbers))
                out.append([where(n) for n in numbers])
            out.append(_digest(body))
        else:
            out.append((b.kind, _digest(data[b.body : b.end])))
    return repr(out).encode("latin-1")
