"""
redactor_common/core/image_svg.py

The XMP packet inside an SVG drawing, for image_meta. An SVG is text: the
packet is an <x:xmpmeta> element in the <metadata> element of the drawing.
Only that element is added, replaced or removed; every other byte of the file
stays, so comments, layout and other programs' data (Inkscape's own RDF, for
one) are untouched.

The packet is written in plain ASCII with character references, so it is right
whatever encoding the file declares. UTF-16 files are refused.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from xml.parsers import expat

from redactor_common.core.image_error import ImageMetaError

_SVG = "http://www.w3.org/2000/svg"
_XMPMETA = "adobe:ns:meta/ xmpmeta"
_BOM = b"\xef\xbb\xbf"
_ROOT = re.compile(rb"<(?:[\w.-]+:)?svg[\s/>]")
_LENGTH = re.compile(r"\s*([0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?)\s*(px|pt|pc|mm|cm|in)?\s*$")
_UNIT = {None: 1.0, "px": 1.0, "pt": 4 / 3, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0}


def is_svg(data: bytes) -> bool:
    """The first element of the file is <svg>; what may stand before it is skipped."""
    pos = len(_BOM) if data.startswith(_BOM) else 0
    while True:
        while data[pos : pos + 1] in (b" ", b"\t", b"\r", b"\n"):
            pos += 1
        if data.startswith(b"<?", pos):
            end = data.find(b"?>", pos) + 2
        elif data.startswith(b"<!--", pos):
            end = data.find(b"-->", pos + 4) + 3
        elif data.startswith(b"<!DOCTYPE", pos):
            end = _doctype_end(data, pos)
        else:
            return bool(_ROOT.match(data, pos))
        if end <= pos:
            return False
        pos = end


def _doctype_end(data: bytes, pos: int) -> int:
    inside = quote = 0
    for at in range(pos, min(len(data), pos + 65536)):
        c = data[at]
        if quote:
            quote = 0 if c == quote else quote
        elif c in b"\"'":
            quote = c
        elif c == 0x5B:  # [
            inside = 1
        elif c == 0x5D:  # ]
            inside = 0
        elif c == 0x3E and not inside:  # >
            return at + 1
    return -1


@dataclass
class _Found:
    root_end: int = -1  # just after the start tag of <svg>
    prefix: str = ""  # "svg:" when the drawing uses one
    meta: tuple[int, int, int, int] | None = None  # <metadata>: start, end of its start tag, its end tag, end
    xmp: tuple[int, int] | None = None
    attributes: dict[str, str] | None = None


def _tag_end(data: bytes, pos: int) -> int:
    quote = 0
    for at in range(pos, len(data)):
        c = data[at]
        if quote:
            quote = 0 if c == quote else quote
        elif c in b"\"'":
            quote = c
        elif c == 0x3E:
            return at + 1
    raise ImageMetaError("Damaged SVG: a tag has no end.")


def _find(data: bytes) -> _Found:
    found, stack = _Found(), []
    parser = expat.ParserCreate(namespace_separator=" ")

    def start(name, attributes):
        at = parser.CurrentByteIndex
        if not stack:
            if name != f"{_SVG} svg" and name != "svg":
                raise ImageMetaError("Not an SVG drawing.")
            found.root_end, found.attributes = _tag_end(data, at), attributes
            tag = data[at + 1 : found.root_end].split(None, 1)[0].decode("latin-1")
            found.prefix = tag.split(":")[0] + ":" if ":" in tag else ""
            if data[found.root_end - 2 : found.root_end] == b"/>":
                raise ImageMetaError("This SVG is empty, so it cannot hold tags.")
        stack.append((name, at))

    def end(name):
        at = parser.CurrentByteIndex
        _, begin = stack.pop()
        where = [n for n, _ in stack]
        mine = name == _XMPMETA and len(where) == 2 and where[1].split(" ")[-1] == "metadata" and found.xmp is None
        metadata = len(where) == 1 and name.split(" ")[-1] == "metadata" and found.meta is None
        if not (mine or metadata):
            return
        odd = ImageMetaError("The metadata of this SVG is built in a way that cannot be edited.")
        if data[begin : begin + 1] != b"<":  # it comes out of an entity
            raise odd
        head = _tag_end(data, begin)
        empty = data[head - 2 : head] == b"/>"
        if not empty and data[at : at + 2] != b"</":
            raise odd
        finish = head if empty else _tag_end(data, at)
        if mine:
            # Of the first <metadata> only: that one is still open here, so found.meta is not known yet.
            if found.meta is None:
                found.xmp = begin, finish
        else:
            found.meta = begin, head, head if empty else at, finish

    parser.StartElementHandler, parser.EndElementHandler = start, end
    try:
        parser.Parse(data, True)
    except expat.ExpatError as exc:
        raise ImageMetaError(f"Damaged SVG: {exc}.") from exc
    except ValueError as exc:  # an encoding that expat does not know
        raise ImageMetaError("The text encoding of this SVG is not supported.") from exc
    return found


def get_xmp(data: bytes) -> bytes | None:
    if b"xmpmeta" not in data:
        return None
    if _find(data).xmp is None:
        return None
    # Out of the whole document, because prefixes and entities may be declared outside the packet.
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError) as exc:
        raise ImageMetaError(f"Damaged SVG: {exc}.") from exc
    metadata = next(e for e in root if isinstance(e.tag, str) and e.tag.split("}")[-1] == "metadata")
    found = metadata.find("{adobe:ns:meta/}xmpmeta")
    if found is None:
        return None
    found.tail = None
    return ET.tostring(found, encoding="utf-8")


def set_xmp(data: bytes, packet: bytes | None) -> bytes:
    """`packet` is a complete XMP packet; only its x:xmpmeta element goes in. None takes it out, with a <metadata> that is empty then."""
    found = _find(data)
    text = b""
    if packet is not None:
        start, end = packet.find(b"<x:xmpmeta"), packet.rfind(b"</x:xmpmeta>")
        if start < 0 or end < 0:
            raise ImageMetaError("The XMP packet is not recognisable.")
        text = ET.tostring(ET.fromstring(packet[start : end + len(b"</x:xmpmeta>")]), encoding="us-ascii")
        text = text[text.find(b"<x:xmpmeta") :]  # without the XML declaration
    if found.xmp:
        new = data[: found.xmp[0]] + text + data[found.xmp[1] :]
        return new if text else _without_empty(new)
    if not text:
        return _without_empty(data)
    if found.meta is None:
        tag = f"{found.prefix}metadata".encode("latin-1")
        return data[: found.root_end] + b"<" + tag + b">" + text + b"</" + tag + b">" + data[found.root_end :]
    begin, head, close, _ = found.meta
    if head == close and data[head - 2 : head] == b"/>":  # <metadata/>
        tag = data[begin + 1 : head - 2].split(None, 1)[0].rstrip(b"/")
        return data[: head - 2] + b">" + text + b"</" + tag + b">" + data[head:]
    return data[:head] + text + data[head:]


def _without_empty(data: bytes) -> bytes:
    """An empty <metadata> without attributes says nothing."""
    meta = _find(data).meta
    if meta is None:
        return data
    begin, head, close, end = meta
    bare = b" " not in data[begin:head].rstrip(b"/> ") and b"=" not in data[begin:head]
    return data[:begin] + data[end:] if bare and not data[head:close].strip() else data


def size(data: bytes) -> tuple[int, int]:
    """Width and height in pixels, as far as the drawing says."""
    found = _find(data).attributes or {}
    out = []
    for key in ("width", "height"):
        match = _LENGTH.match(found.get(key, ""))
        out.append(float(match.group(1)) * _UNIT[match.group(2)] if match else 0.0)
    if not all(out):
        try:
            box = [float(x) for x in re.split(r"[\s,]+", found.get("viewBox", "").strip())]
        except ValueError:
            box = []
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            raise ImageMetaError("This SVG does not say how large it is.")
        if out[0]:
            out[1] = out[0] * box[3] / box[2]
        elif out[1]:
            out[0] = out[1] * box[2] / box[3]
        else:
            out = box[2:]
    return max(1, round(out[0])), max(1, round(out[1]))


def signature(data: bytes) -> bytes:
    """Everything except the XMP. <metadata id="m"/> and <metadata id="m"></metadata> say the same and count as the same."""
    data = set_xmp(data, None)
    meta = _find(data).meta
    if meta is None or data[meta[1] : meta[2]].strip():
        return data
    return data[: meta[1] - 1].rstrip(b"/ \t\r\n") + b"/>" + data[meta[3] :]
