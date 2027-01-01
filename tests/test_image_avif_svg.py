"""Tags in AVIF pictures and SVG drawings (core/image_avif.py, core/image_svg.py), through image_meta and image_tags."""

from __future__ import annotations

import os
import struct
import sys

import pytest

from redactor_common.core import face_regions, image_avif, image_svg, image_tags
from redactor_common.core import image_meta as im

sys.path.insert(0, os.path.dirname(__file__))
import avif_samples  # noqa: E402

ALL = {
    "title": "Blåne & <dawn>", "description": "one\ntwo", "tags": ["harbour", "ships"], "creator": ["Hansen, A."], "rights": "Public domain",
    "rating": 4, "date": "1912-04", "people": ["Åse"], "place": "Kristiansand", "source_url": "https://example.org/a?b=1&c=2",
    "site": "Archive", "series": "Ports", "notes": "n",
}
NONE = {k: None for k in ALL}
AVIF = {k: getattr(avif_samples, k) for k in ("PLAIN", "TURNED", "MOVING", "OTHER_ENCODER")}
NS = 'xmlns="http://www.w3.org/2000/svg"'
SVG = {
    "plain": f'<svg {NS} width="40" height="20"><title>x</title><rect width="9" height="9"/></svg>',
    "prolog": f'\ufeff<?xml version="1.0" encoding="UTF-8"?>\n<!-- <svg> > -->\n<!DOCTYPE svg SYSTEM "a>b" [\n<!ENTITY ns "http://www.w3.org/2000/svg">\n]>\n'
    '<svg xmlns="&ns;" viewBox="0 0 30 60" data-x="a>b">\r\n<g/></svg>\n',
    "prefix": '<s:svg xmlns:s="http://www.w3.org/2000/svg" width="1in" viewBox="0 0 2 1"><s:g/></s:svg>',
    "inkscape": f'<svg {NS} xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" width="9" height="9"><metadata id="m"><rdf:RDF/></metadata></svg>',
    "empty metadata": f'<svg {NS} width="9" height="9"><metadata\n id="m" />\n<g/></svg>',
    "bare metadata": f'<svg {NS} width="9" height="9"><metadata/><g/></svg>',
}
SVG = {k: v.encode("utf-8") for k, v in SVG.items()}
FILES = {**AVIF, **SVG}


def every(d=None):
    d = d or FILES
    return pytest.mark.parametrize("data", list(d.values()), ids=list(d))


@every()
def test_all_fields_go_in_and_out_again(data):
    first = im.write_meta_bytes(data, ALL)
    assert im.read_meta_bytes(first) == ALL and im.verify_edit(data, first, ALL) == (True, "")
    second = im.write_meta_bytes(first, {"tags": ["one"], "title": None})
    assert im.verify_edit(first, second, {"tags": ["one"], "title": None}) == (True, "")
    assert im.read_meta_bytes(second) == {k: v for k, v in {**ALL, "tags": ["one"]}.items() if k != "title"}
    gone = im.write_meta_bytes(second, NONE)
    assert im.read_meta_bytes(gone) == {} and im.verify_edit(data, gone, {}) == (True, "")


@every()
def test_saving_often_does_not_make_the_file_grow(data):
    once = im.write_meta_bytes(data, {"title": "a"})
    again = once
    for title in "bcdef":
        again = im.write_meta_bytes(again, {"title": title})
    assert len(again) == len(once)


@every({k: v for k, v in FILES.items() if k not in ("TURNED", "bare metadata", "empty metadata")})
def test_taking_the_tags_out_gives_the_old_file_back(data):
    back = im.write_meta_bytes(im.write_meta_bytes(data, ALL), NONE)
    assert back == data or im.detect_format(data) == im.FORMAT_AVIF and len(back) == len(data)


@every(AVIF)
def test_avif_every_item_still_points_at_the_same_bytes(data):
    def items(d):
        meta = image_avif._read(d)[1]
        return {i: image_avif._item(d, meta, i) for i in meta.infos if i != image_avif._xmp_item(meta)}

    new = im.write_meta_bytes(data, ALL)
    assert items(new) == items(data) and len(new) > len(data)


def test_avif_an_animation_keeps_its_frames():
    def frames(d):
        top = image_avif._read(d)[0]
        moov = next(b for b in top if b.kind == b"moov")
        return [d[n : n + 40] for c in image_avif._chunk_lists(d, moov.body, moov.end) for n in image_avif._chunks(d, c)[2]]

    data = AVIF["MOVING"]
    new = im.write_meta_bytes(data, ALL)
    assert frames(data) and [f[:20] for f in frames(new)] == [f[:20] for f in frames(data)]


@every(AVIF)
def test_avif_a_changed_picture_is_noticed(data):
    new = bytearray(im.write_meta_bytes(data, ALL))
    meta = image_avif._read(bytes(new))[1]
    start, _ = image_avif._ranges(bytes(new), meta, meta.primary)[0]
    new[start + 3] ^= 1
    assert im.verify_edit(data, bytes(new), ALL) == (False, "the image data would have changed")


def test_avif_a_last_box_without_length_gets_one():
    data = AVIF["PLAIN"]
    last = image_avif._read(data)[0][-1]
    assert last.kind == b"mdat"
    data = data[: last.start] + b"\x00\x00\x00\x00" + data[last.start + 4 :]
    new = im.write_meta_bytes(data, ALL)
    assert im.verify_edit(data, new, ALL) == (True, "") and [b.kind for b in image_avif._read(new)[0]][-2:] == [b"mdat", b"mdat"]


def test_avif_size_turn_and_camera():
    assert im.read_shape_bytes(AVIF["PLAIN"]) == (32, 20, 1) and im.read_shape_bytes(AVIF["TURNED"]) == (20, 32, 1)
    assert im.read_meta_bytes(AVIF["TURNED"]) == {"tags": ["old"]} and im.read_exif_bytes(AVIF["TURNED"])["make"] == "Camera"
    assert im.read_exif_bytes(im.write_meta_bytes(AVIF["TURNED"], ALL))["make"] == "Camera"


@every(AVIF)
def test_avif_cut_short_or_spoilt_never_crashes(data):
    for n in range(0, len(data), 7):
        spoilt = bytearray(data)
        spoilt[n] ^= 0xFF
        for d in (data[:n], bytes(spoilt)):
            try:
                new = im.write_meta_bytes(d, {"title": "x"})
                im.verify_edit(d, new, {"title": "x"})
            except im.ImageMetaError:
                pass


def test_avif_with_fragments_is_left_alone():
    data = AVIF["PLAIN"] + struct.pack(">I", 8) + b"moof"
    with pytest.raises(im.ImageMetaError, match="animated"):
        im.write_meta_bytes(data, ALL)


def test_faces_in_avif():
    new = face_regions.write(AVIF["TURNED"], {"Åse": (0.1, 0.2, 0.3, 0.4)})
    assert face_regions.read(new)["Åse"] == pytest.approx((0.1, 0.2, 0.3, 0.4), abs=1e-5)


def test_svg_sizes():
    sizes = {k: im.read_shape_bytes(v)[:2] for k, v in SVG.items() if k in ("plain", "prolog", "prefix")}
    assert sizes == {"plain": (40, 20), "prolog": (30, 60), "prefix": (96, 48)}


def test_svg_keeps_the_declared_encoding():
    data = f'<?xml version="1.0" encoding="ISO-8859-1"?><svg {NS} width="9" height="9"><title>Blåne</title></svg>'.encode("latin-1")
    new = im.write_meta_bytes(data, ALL)
    assert im.read_meta_bytes(new) == ALL and "Blåne".encode("latin-1") in new


def test_svg_prefixes_and_entities_from_outside_the_packet():
    data = (
        '<!DOCTYPE svg [<!ENTITY x "adobe:ns:meta/">]><svg xmlns="http://www.w3.org/2000/svg" xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" width="9" height="9"><metadata><?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="&x;"><rdf:RDF><rdf:Description rdf:about=""><dc:format>image/svg+xml</dc:format><dc:subject><rdf:Bag><rdf:li>old</rdf:li>'
        '</rdf:Bag></dc:subject></rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?></metadata></svg>'
    ).encode()
    new = im.write_meta_bytes(data, {"title": "t"})
    assert im.read_meta_bytes(new) == {"tags": ["old"], "title": "t"} and b"image/svg+xml" in new and new.count(b"xpacket") == 2
    assert im.verify_edit(data, new, {"title": "t"}) == (True, "")


@pytest.mark.parametrize(
    "data, why",
    [
        (f"<svg {NS}/>".encode(), "empty"),
        (f"<svg {NS}><g></svg>".encode(), "Damaged SVG"),
        (f"<svg {NS}></svg>".encode("utf-16"), "UTF-16"),
        (b"<html><svg></svg></html>", "Not a supported"),
        (b"<!-- <svg>", "Not a supported"),
        (b"", "Not a supported"),
    ],
)
def test_svg_that_cannot_hold_tags(data, why):
    with pytest.raises(im.ImageMetaError, match=why):
        im.write_meta_bytes(data, ALL)


def test_svg_entity_bomb_is_refused():
    lines = "".join(f'<!ENTITY e{i} "{f"&e{i - 1};" * 10}">' for i in range(1, 12))
    data = f'<!DOCTYPE svg [<!ENTITY e0 "xxxxxxxxxx">{lines}]><svg {NS}><text>&e11;</text></svg>'.encode()
    with pytest.raises(im.ImageMetaError):
        im.write_meta_bytes(data, ALL)


@pytest.mark.parametrize("name, data", [("a.avif", AVIF["PLAIN"]), ("a.svg", SVG["plain"])])
def test_saving_a_file_keeps_its_date(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    os.utime(path, ns=(10**18, 10**18))
    assert image_tags.save_tags(str(path), ALL, expected={}) == ALL == image_tags.read_tags(str(path))
    assert path.stat().st_mtime_ns == 10**18 and os.listdir(tmp_path) == [name]


def test_what_is_an_svg():
    assert all(image_svg.is_svg(d) for d in SVG.values()) and not image_svg.is_svg(b"<svgfoo>") and not image_svg.is_svg(b"<!DOCTYPE svg [ >")
