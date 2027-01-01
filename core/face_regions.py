"""
redactor_common/core/face_regions.py

Whose face is where in a picture: the standard face regions (XMP
mwg-rs:Regions), as other photo programs write and read them. Works on the
bytes of a picture; image_tags does the files.

Here a place is (x, y, w, h) as parts of the UPRIGHT picture, 0 to 1, with x
and y the top left corner. In the file it is the middle of the face, in the
picture as stored, before the camera's "turned" mark is applied: that is what
the standard (MWG) asks for.

What other programs wrote about a face, and regions that are not faces, stay.

Promoted 2027-01-01 from imageredactor. Qt-free, no Pillow.
"""

from __future__ import annotations

from typing import Mapping

from redactor_common.core import image_meta as im

ET = im.ET
MWG, AREA = "http://www.metadataworkinggroup.com/schemas/regions/", "http://ns.adobe.com/xmp/sType/Area#"
DIM = "http://ns.adobe.com/xap/1.0/sType/Dimensions#"
Place = tuple[float, float, float, float]
SAME_FACE = 0.3   # two boxes that overlap this much (of both together) are the same face
_q = im._q
_LI, _DESC, _TYPE = _q(im.NS_RDF, "li"), _q(im.NS_RDF, "Description"), _q(im.NS_RDF, "parseType")
# a point of the stored picture -> the same point of the upright one, by the number in the file (1-8)
_UP = {1: lambda x, y: (x, y), 2: lambda x, y: (1 - x, y), 3: lambda x, y: (1 - x, 1 - y), 4: lambda x, y: (x, 1 - y),
       5: lambda x, y: (y, x), 6: lambda x, y: (1 - y, x), 7: lambda x, y: (1 - y, 1 - x), 8: lambda x, y: (y, 1 - x)}
_DOWN = {**_UP, 6: _UP[8], 8: _UP[6]}


def overlap(a, b) -> float:
    """0 to 1: the part two boxes share"""
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / (a[2] * a[3] + b[2] * b[3] - w * h)


def _turn(box, how) -> Place:
    (x1, y1), (x2, y2) = how(box[0], box[1]), how(box[0] + box[2], box[1] + box[3])
    return min(x1, x2), min(y1, y2), abs(x1 - x2), abs(y1 - y2)


# --- the XML: every value may be an attribute or an element, straight in the item or in a Description inside it ---


def _holder(e):
    inner = e.find(_DESC)
    return e if inner is None else inner


def _get(e, key) -> str:
    e = _holder(e)
    return (e.get(key) or e.findtext(key) or "").strip()


def _take(e, key) -> None:
    e = _holder(e)
    e.attrib.pop(key, None)
    for child in e.findall(key):
        e.remove(child)


def _sub(parent, ns, name, text=None):
    e = ET.SubElement(parent, _q(ns, name))
    if text is None:
        e.set(_TYPE, "Resource")
    else:
        e.text = text
    return e


def _regions(root):
    """(the Regions element or None, its faces: [(list, item, name, box as stored or None)])"""
    top = next((e for d in im._descriptions(root) for e in d.findall(_q(MWG, "Regions"))), None)
    faces = []
    if top is not None:
        for bag in [*top.iter(_q(im.NS_RDF, "Bag")), *top.iter(_q(im.NS_RDF, "Seq"))]:
            for li in bag.findall(_LI):
                area = _holder(li).find(_q(MWG, "Area"))
                if area is None or _get(li, _q(MWG, "Type")).casefold() not in ("face", ""):
                    continue
                try:
                    x, y, w, h = (float(_get(area, _q(AREA, k))) for k in "xywh")
                    box = (x - w / 2, y - h / 2, w, h) if w > 0 and h > 0 else None
                except ValueError:
                    box = None
                faces.append((bag, li, _get(li, _q(MWG, "Name")), box))
    return top, faces


def _fits(top, w, h) -> bool:
    """False when the picture was cropped or turned by a program that left the places as they were"""
    dims = _holder(top).find(_q(MWG, "AppliedToDimensions"))
    try:
        a, b = float(_get(dims, _q(DIM, "w"))), float(_get(dims, _q(DIM, "h")))
        return a <= 0 or b <= 0 or abs(a * h - b * w) <= .02 * max(a * h, b * w)
    except (ValueError, AttributeError):
        return True


def _packet(data):
    return im._GET_XMP[im.detect_format(data)](data)


# --- reading and writing ---


def read(data: bytes) -> dict[str, Place]:
    """{name: place} of the faces that have a name. Raises ImageMetaError when
    the picture is damaged or cut short; XMP that cannot be parsed gives {}."""
    packet = _packet(data)
    try:
        root = im._parse_packet(packet) if packet else None
    except im.ImageMetaError:
        return {}
    top, faces = _regions(root) if root is not None else (None, [])
    if not any(name and box for _, _, name, box in faces):
        return {}
    w, h, turned = im.read_shape_bytes(data)
    return {name: _turn(box, _UP[turned]) for _, _, name, box in faces if name and box} if _fits(top, w, h) else {}


def write(data: bytes, places: Mapping[str, Place | None], renamed: Mapping[str, str] | None = None) -> bytes:
    """`data` with these names at these places. None: the name is taken off its face. A face that is there already gets the new
    name; what other programs wrote about it, and all other regions, stay."""
    places, renamed = dict(places), renamed or {}
    packet = _packet(data)
    root = im._parse_packet(packet) if packet else None  # raises rather than overwrite what cannot be read
    if root is None:
        if all(p is None for p in places.values()):
            return data
        root = im._new_root()
    w, h, turned = im.read_shape_bytes(data)
    top, faces = _regions(root)
    fold = {n.casefold(): p for n, p in places.items()}
    new_name = {a.casefold(): b for a, b in renamed.items()}
    if top is not None and not _fits(top, w, h) and any(p is not None for p in places.values()):
        raise im.ImageMetaError("has face places from before it was cropped or turned, so no new one can be added")
    changed = False
    for bag, li, name, _ in faces:
        if not name:
            continue
        if name.casefold() in new_name:
            _take(li, _q(MWG, "Name"))
            _sub(_holder(li), MWG, "Name", new_name[name.casefold()])
            changed = True
        elif name.casefold() in fold:
            _take(li, _q(MWG, "Name"))
            changed = True
    for name, place in places.items():
        if place is None:
            continue
        x, y = max(0., place[0]), max(0., place[1])
        place = x, y, min(1., place[0] + place[2]) - x, min(1., place[1] + place[3]) - y
        box = _turn(place, _DOWN[turned])
        at = max((f for f in _regions(root)[1] if f[3]), key=lambda f: overlap(f[3], box), default=None)
        if at and overlap(at[3], box) >= SAME_FACE:
            _take(at[1], _q(MWG, "Name"))
            _sub(_holder(at[1]), MWG, "Name", name)
        else:
            _add(root, name, box, w, h)
        changed = True
    if not changed:
        return data
    top, faces = _regions(root)
    plain = {_q(MWG, k) for k in ("Name", "Type", "Area")}
    for bag, li, name, _ in faces:  # a place without a name, with nothing else said about it, is of no use
        e = _holder(li)
        if not name and not {c.tag for c in e} - plain and not {k for k in e.attrib if k.startswith("{")} - plain - {_TYPE, _q(im.NS_RDF, "about")}:
            bag.remove(li)
    if top is not None and not any(True for _ in top.iter(_LI)):
        for d in im._descriptions(root):
            for e in d.findall(_q(MWG, "Regions")):
                d.remove(e)
    packet = None if im._is_empty(root) else im._serialize(root)
    return im._SET_XMP[im.detect_format(data)](data, packet)


def _add(root, name, box, w, h) -> None:
    top, _ = _regions(root)
    if top is None:
        desc = (im._descriptions(root) or [None])[0]
        if desc is None:
            rdf = root.find(_q(im.NS_RDF, "RDF"))
            desc = ET.SubElement(root if rdf is None else rdf, _DESC, {_q(im.NS_RDF, "about"): ""})
        top = _sub(desc, MWG, "Regions")
        dims = _sub(top, MWG, "AppliedToDimensions")
        for key, value in (("w", str(w)), ("h", str(h)), ("unit", "pixel")):
            _sub(dims, DIM, key, value)
    hold = _holder(top)
    items = hold.find(_q(MWG, "RegionList"))
    if items is None:
        items = ET.SubElement(hold, _q(MWG, "RegionList"))
    bag = next((b for b in (items.find(_q(im.NS_RDF, k)) for k in ("Bag", "Seq")) if b is not None), None)
    if bag is None:
        bag = ET.SubElement(items, _q(im.NS_RDF, "Bag"))
    li = ET.SubElement(bag, _LI, {_TYPE: "Resource"})
    _sub(li, MWG, "Name", name)
    _sub(li, MWG, "Type", "Face")
    area = _sub(li, MWG, "Area")
    x, y, bw, bh = box
    for key, value in (("x", x + bw / 2), ("y", y + bh / 2), ("w", bw), ("h", bh)):
        _sub(area, AREA, key, f"{value:.6f}")
    _sub(area, AREA, "unit", "normalized")
