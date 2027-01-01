"""
redactor_common/core/image_tags.py

The tags in a picture FILE, for an app where the user edits them: read them
quickly, and save them without the picture becoming another file.

- read_tags(path)   the managed fields (image_meta.FIELDS)
- read_faces(path)  whose face is where (face_regions)
- save_tags(...)    fields, faces and renamed people in one all-or-nothing save

The difference from image_meta.write_meta(): that one commits a new file and
sends the old one to the Recycle Bin. Here the file keeps its permissions,
dates and streams (file_swap), nothing goes to the bin, and a save can be told
what the fields held when they were read, so that another program's change is
not overwritten.

Promoted 2027-01-01 from imageredactor. Qt-free, no Pillow.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping, TypeVar

from redactor_common.core import face_regions, image_meta
from redactor_common.core.face_regions import Place
from redactor_common.core.file_swap import SwapError, swap_bytes
from redactor_common.core.image_meta import ImageMetaError

HEAD = 256 * 1024
T = TypeVar("T")


def _from_file(path: str, read: Callable[[bytes], T]) -> T:
    """`read` of the picture's bytes. A JPEG keeps its tags at the start, so
    the rest of the file is read only when the start was not enough."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(HEAD)
            if head[:3] == b"\xff\xd8\xff" and len(head) == HEAD:
                try:
                    return read(head)
                except ImageMetaError:
                    pass
            return read(head + handle.read())
    except OSError as exc:
        raise ImageMetaError(f"cannot be read: {exc.strerror or exc}") from exc


def read_tags(path: str) -> dict[str, Any]:
    """The managed fields in the picture. Raises ImageMetaError when this
    kind of file cannot hold them, or the file is damaged or unreadable."""
    return _from_file(path, image_meta.read_meta_bytes)


def read_faces(path: str) -> dict[str, Place]:
    """Whose face is where: {name: (x, y, w, h)} as parts of the upright
    picture. {} when nothing is known, also for a file that cannot be read."""
    try:
        return _from_file(path, face_regions.read)
    except ImageMetaError:
        return {}


def save_tags(
    path: str,
    changes: Mapping[str, Any],
    *,
    expected: Mapping[str, Any] | None = None,
    faces: Mapping[str, Place | None] | None = None,
    renamed: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Write `changes` (None or empty removes a field) into the picture and
    return the fields it holds afterwards.

    `expected`: what the changed fields held when they were read. If the file
    says otherwise now, nothing is written.
    `faces`: {name: where that face is, or None to forget it}. A person taken
    out of "people" loses the place too.
    `renamed`: {old: new} for people, so that the place follows the name.

    All or nothing: raises ImageMetaError (ValueError for a bad field value)
    with the picture as it was. The messages are fit to show after its name."""
    try:
        with open(path, "rb") as handle:
            old = handle.read()
    except OSError as exc:
        raise ImageMetaError(f"cannot be read: {exc.strerror or exc}") from exc
    before = image_meta.read_meta_bytes(old)
    if expected is not None:
        moved = [k.replace("_", " ").capitalize() for k in changes if before.get(k) != expected.get(k)]
        if moved:
            raise ImageMetaError(
                "was changed by another program since it was opened (" + ", ".join(moved) + "). Refresh first."
            )
    new = image_meta.write_meta_bytes(old, changes)
    places, names = dict(faces or {}), {}
    if "people" in changes:
        stay = {n.casefold() for n in image_meta.read_meta_bytes(new).get("people", [])}
        for name in before.get("people", []):
            if name.casefold() in stay or name in places:
                continue
            to = (renamed or {}).get(name, "")
            if to.casefold() in stay:
                names[name] = to
            else:
                places[name] = None
    if places or names:
        new = face_regions.write(new, places, names)
    if new != old:
        ok, why = image_meta.verify_edit(old, new, changes)
        if ok and places:
            got = {n.casefold(): p for n, p in face_regions.read(new).items()}
            ok = all((p is None) == (got.get(n.casefold()) is None) for n, p in places.items())
            why = "the place of the face did not read back as written"
        if not ok:
            raise ImageMetaError(f"left untouched: {why}")
        try:
            swap_bytes(path, old, new)
        except SwapError as exc:
            raise ImageMetaError(str(exc)) from exc
    return image_meta.read_meta_bytes(new)
