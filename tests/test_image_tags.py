"""Tests for core/file_swap.py, core/face_regions.py, core/image_tags.py and image_meta.read_shape_bytes."""

from __future__ import annotations

import os
import stat
import struct
import sys

import pytest

from redactor_common.core import face_regions, file_swap, image_tags
from redactor_common.core import image_meta as im
from test_image_meta import _encode, _with_exif, make_tiff

BOX = (0.1, 0.2, 0.3, 0.25)
NS = ('xmlns:mwg-rs="http://www.metadataworkinggroup.com/schemas/regions/" xmlns:stArea="http://ns.adobe.com/xmp/sType/Area#" '
      'xmlns:stDim="http://ns.adobe.com/xap/1.0/sType/Dimensions#" xmlns:z="http://example.com/z/"')
# As another program writes it: everything in attributes, a name with an id of its own, and a pet.
FOREIGN = f"""<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" {NS}><mwg-rs:Regions rdf:parseType="Resource">
<mwg-rs:AppliedToDimensions stDim:w="%d" stDim:h="%d" stDim:unit="pixel"/><mwg-rs:RegionList><rdf:Bag>
<rdf:li><rdf:Description mwg-rs:Name="Zed" mwg-rs:Type="Face" z:id="7"><mwg-rs:Area stArea:x="0.25" stArea:y="0.325"
 stArea:w="0.3" stArea:h="0.25" stArea:unit="normalized"/></rdf:Description></rdf:li>
<rdf:li><rdf:Description mwg-rs:Name="Rex" mwg-rs:Type="Pet"><mwg-rs:Area stArea:x="0.7" stArea:y="0.7" stArea:w="0.1"
 stArea:h="0.1" stArea:unit="normalized"/></rdf:Description></rdf:li>
</rdf:Bag></mwg-rs:RegionList></mwg-rs:Regions></rdf:Description></rdf:RDF></x:xmpmeta>"""


def near(a, b):
    return all(abs(x - y) < 1e-4 for x, y in zip(a, b))


def turned_mark(number: int, endian: str = "<") -> bytes:
    """An EXIF block that holds only the orientation."""
    return ((b"II" if endian == "<" else b"MM") + struct.pack(endian + "HI", 42, 8)
            + struct.pack(endian + "HHHIHHI", 1, 0x0112, 3, 1, number, 0, 0))


def picture(fmt: str, turned: int = 1, endian: str = "<") -> bytes:
    data = make_tiff() if fmt == "tiff" else _encode(fmt)
    return data if turned == 1 or fmt == "tiff" else _with_exif(fmt, data, turned_mark(turned, endian))


@pytest.fixture
def jpeg(tmp_path):
    path = tmp_path / "a.jpg"
    path.write_bytes(picture("jpeg"))
    return path


# --- file_swap ----------------------------------------------------------------


def test_swap_keeps_dates_and_leaves_nothing_behind(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"old")
    os.utime(path, (1_000_000_000, 1_100_000_000))
    before = os.stat(path)
    file_swap.swap_bytes(str(path), b"old", b"new and longer")
    after = os.stat(path)
    assert path.read_bytes() == b"new and longer" and os.listdir(tmp_path) == ["a.bin"]
    assert after.st_mtime_ns == before.st_mtime_ns and after.st_mode == before.st_mode
    if sys.platform == "win32":
        assert after.st_ctime_ns == before.st_ctime_ns


@pytest.mark.skipif(sys.platform != "win32", reason="NTFS streams")
def test_swap_keeps_extra_streams(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"old")
    try:
        with open(f"{path}:note", "wb") as handle:
            handle.write(b"kept")
    except OSError:
        pytest.skip("this disk has no streams")
    file_swap.swap_bytes(str(path), b"old", b"new")
    with open(f"{path}:note", "rb") as handle:
        assert handle.read() == b"kept"


def test_swap_refuses_a_file_that_changed_meanwhile(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"somebody else's")
    with pytest.raises(file_swap.SwapError, match="another program"):
        file_swap.swap_bytes(str(path), b"old", b"new")
    assert path.read_bytes() == b"somebody else's" and os.listdir(tmp_path) == ["a.bin"]


def test_swap_refuses_read_only_and_missing_files(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"old")
    os.chmod(path, stat.S_IREAD)
    with pytest.raises(file_swap.SwapError, match="read-only"):
        file_swap.swap_bytes(str(path), b"old", b"new")
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    assert path.read_bytes() == b"old"
    with pytest.raises(file_swap.SwapError, match="could not be written"):
        file_swap.swap_bytes(str(tmp_path / "gone"), b"", b"new")


@pytest.mark.parametrize("after_the_swap", [False, True])
def test_a_failing_swap_puts_the_old_file_back(tmp_path, monkeypatch, after_the_swap):
    path = tmp_path / "a.bin"
    path.write_bytes(b"old")
    real = file_swap._replace

    def broken(target, temp, backup):
        if after_the_swap:
            real(target, temp, backup)
            with open(target, "wb") as handle:
                handle.write(b"half")
        else:
            raise OSError("disk trouble")

    monkeypatch.setattr(file_swap, "_replace", broken)
    with pytest.raises(file_swap.SwapError):
        file_swap.swap_bytes(str(path), b"old", b"new")
    assert path.read_bytes() == b"old" and os.listdir(tmp_path) == ["a.bin"]


# --- size and turn --------------------------------------------------------------


@pytest.mark.parametrize("endian", "<>")
@pytest.mark.parametrize("fmt", ["jpeg", "png", "webp"])
def test_size_and_turn(fmt, endian):
    assert im.read_shape_bytes(picture(fmt)) == (23, 17, 1)
    for number in range(2, 9):
        assert im.read_shape_bytes(picture(fmt, number, endian)) == (23, 17, number)
    assert im.read_shape_bytes(picture(fmt, 99, endian)) == (23, 17, 1)


@pytest.mark.parametrize("endian", "<>")
def test_size_of_a_tiff(endian):
    assert im.read_shape_bytes(make_tiff(endian)) == (1, 1, 1)


def test_turn_from_the_xmp_only_when_exif_has_none():
    packet = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
              b'xmlns:tiff="http://ns.adobe.com/tiff/1.0/" tiff:Orientation="6"/></rdf:RDF></x:xmpmeta>')
    assert im.read_shape_bytes(im._SET_XMP["jpeg"](picture("jpeg"), packet))[2] == 6
    assert im.read_shape_bytes(im._SET_XMP["jpeg"](picture("jpeg", 3), packet))[2] == 3


@pytest.mark.parametrize("fmt", ["jpeg", "png", "webp", "tiff"])
def test_a_picture_cut_short_gives_a_friendly_error(fmt):
    data = picture(fmt)
    for length in (9, 14, 20, 30):
        try:
            im.read_shape_bytes(data[:length])
        except im.ImageMetaError:
            pass


# --- tags and faces ---------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["jpeg", "png", "webp", "tiff"])
@pytest.mark.parametrize("turned", range(1, 9))
def test_faces_in_every_format_and_turn(tmp_path, fmt, turned):
    path = tmp_path / f"a.{fmt}"
    data = picture(fmt, turned)
    path.write_bytes(data)
    kept = image_tags.save_tags(str(path), {"people": ["Anna", "Bo"], "site": "S", "series": "T"},
                                faces={"Anna": BOX, "Bo": (0.6, 0.5, 0.5, 0.2)})
    assert kept == image_tags.read_tags(str(path)) == {"people": ["Anna", "Bo"], "site": "S", "series": "T"}
    got = image_tags.read_faces(str(path))
    assert near(got["Anna"], BOX) and near(got["Bo"], (0.6, 0.5, 0.4, 0.2))  # cut off at the edge
    assert im.verify_edit(data, path.read_bytes(), {})[0]
    image_tags.save_tags(str(path), {"people": ["Bo"]})
    assert list(image_tags.read_faces(str(path))) == ["Bo"]
    image_tags.save_tags(str(path), {"people": None, "site": "", "series": None})
    assert image_tags.read_faces(str(path)) == {} == image_tags.read_tags(str(path))


def test_stored_as_the_standard_says():
    """Turned 6 is shown a quarter to the right: the top right corner as shown is the top left corner as stored."""
    text = face_regions.write(picture("jpeg", 6), {"Anna": (0.9, 0, 0.1, 0.1)}).decode("latin1")
    assert "<stArea:x>0.050000<" in text and "<stArea:y>0.050000<" in text and "<stDim:w>23<" in text


def test_what_other_programs_wrote_stays(jpeg):
    jpeg.write_bytes(im._SET_XMP["jpeg"](jpeg.read_bytes(), (FOREIGN % (23, 17)).encode()))
    path = str(jpeg)
    assert list(image_tags.read_faces(path)) == ["Zed"] and near(image_tags.read_faces(path)["Zed"], BOX)
    image_tags.save_tags(path, {"people": ["Anna"]}, faces={"Anna": (0.5, 0.1, 0.1, 0.1)})
    assert set(image_tags.read_faces(path)) == {"Zed", "Anna"}
    image_tags.save_tags(path, {}, faces={"Bo": (0.11, 0.2, 0.3, 0.25)})  # the same face gets another name
    assert set(image_tags.read_faces(path)) == {"Bo", "Anna"}
    image_tags.save_tags(path, {}, faces={"Bo": None})
    data = jpeg.read_bytes()
    assert set(image_tags.read_faces(path)) == {"Anna"} and b'id="7"' in data and b"Rex" in data


def test_places_from_before_a_crop_are_not_used(jpeg):
    jpeg.write_bytes(im._SET_XMP["jpeg"](jpeg.read_bytes(), (FOREIGN % (17, 17)).encode()))
    was = jpeg.read_bytes()
    assert image_tags.read_faces(str(jpeg)) == {}
    with pytest.raises(im.ImageMetaError, match="cropped"):
        image_tags.save_tags(str(jpeg), {"people": ["Anna"]}, faces={"Anna": BOX})
    assert jpeg.read_bytes() == was
    assert image_tags.save_tags(str(jpeg), {"people": ["Anna"]}) == {"people": ["Anna"]}


def test_a_renamed_person_keeps_the_place(jpeg):
    image_tags.save_tags(str(jpeg), {"people": ["Anna", "Bo"]}, faces={"Anna": BOX, "Bo": (0.6, 0.5, 0.2, 0.2)})
    image_tags.save_tags(str(jpeg), {"people": ["Anne", "Bo"]}, renamed={"Anna": "Anne"})
    got = image_tags.read_faces(str(jpeg))
    assert set(got) == {"Anne", "Bo"} and near(got["Anne"], BOX)


def test_faces_behind_a_long_start(jpeg):
    """A colour profile of hundreds of KB comes before the tags: the first part of the file is not enough."""
    filler = (b"\xff\xe2" + struct.pack(">H", 65002) + b"\x00" * 65000) * 5
    data = jpeg.read_bytes()
    jpeg.write_bytes(data[:2] + filler + im._SET_XMP["jpeg"](data, (FOREIGN % (23, 17)).encode())[2:])
    assert list(image_tags.read_faces(str(jpeg))) == ["Zed"]


def test_another_programs_change_is_not_overwritten(jpeg):
    image_tags.save_tags(str(jpeg), {"tags": ["theirs"]})
    was = jpeg.read_bytes()
    with pytest.raises(im.ImageMetaError, match=r"since it was opened \(Tags\)"):
        image_tags.save_tags(str(jpeg), {"tags": ["mine"]}, expected={})
    assert jpeg.read_bytes() == was
    assert image_tags.save_tags(str(jpeg), {"title": "T"}, expected={}) == {"tags": ["theirs"], "title": "T"}


def test_bad_values_and_unreadable_files(jpeg, tmp_path):
    was = jpeg.read_bytes()
    with pytest.raises(ValueError):
        image_tags.save_tags(str(jpeg), {"rating": 9})
    with pytest.raises(ValueError):
        im.clean_field("rating", 9)
    assert im.clean_field("tags", ["a", "a", ""]) == ["a"] and im.clean_field("title", "") is None
    assert jpeg.read_bytes() == was
    gone = str(tmp_path / "gone.jpg")
    for call in (image_tags.read_tags, lambda p: image_tags.save_tags(p, {"title": "x"})):
        with pytest.raises(im.ImageMetaError, match="cannot be read"):
            call(gone)
    assert image_tags.read_faces(gone) == {}
