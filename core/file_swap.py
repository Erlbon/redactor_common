"""
redactor_common/core/file_swap.py

Give a file new contents without making it a different file. For small edits
inside a file the user keeps, such as the tags in a picture: no Recycle Bin,
no backup left behind, and everything about the file except its contents
stays as it was.

pipeline.commit_in_place() is the other way to replace a file: it puts a NEW
file in the old one's place and sends the old one to the Recycle Bin. Use that
when the result is a different file (a conversion, a rebuilt archive). A new
file takes the folder's permissions and loses its extra streams; here the swap
is Windows' ReplaceFileW, which keeps the file's own permissions, creation
time, attributes and streams. The change date is put back too, so a folder
sorted by date keeps its order.

On Linux and macOS the mode, dates and extended attributes are copied; the
new file belongs to the user who runs the program.

Promoted 2027-01-01 from imageredactor. Qt-free.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import sys
import time
import uuid


class SwapError(Exception):
    """The file was not changed: it is as it was. The message is fit to show
    after the file's name."""


def swap_bytes(path: str, old: bytes, new: bytes) -> None:
    """Replace the contents of `path`, which must still be `old`, with `new`.

    All or nothing. The new contents are written beside the file and read
    back; the file is compared with `old` a last time, so a change made by
    another program meanwhile is never overwritten; and after the swap it is
    read once more before the old contents are let go. Raises SwapError, with
    the file as it was, when any of that fails or the file is read-only."""
    path = os.fspath(path)
    try:
        stat = os.stat(path)
    except OSError as exc:
        raise SwapError(f"could not be written: {exc.strerror or exc}") from exc
    if not stat.st_mode & 0o200:
        raise SwapError("is write-protected (read-only); left untouched")
    folder = os.path.dirname(os.path.abspath(path))
    mark = uuid.uuid4().hex[:8]
    temp, backup = (os.path.join(folder, f".{mark}.{kind}") for kind in ("redact-new", "redact-old"))
    try:
        with open(temp, "xb") as handle:
            handle.write(new)
            handle.flush()
            os.fsync(handle.fileno())
        if _contents(temp) != new:
            raise SwapError("left untouched: the new file did not read back as written")
        if _contents(path) != old:
            raise SwapError("left untouched: another program is changing it")
        _replace(path, temp, backup)
        if _contents(path) != new:
            raise SwapError("the new file was not intact, so the old one was put back")
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        os.remove(backup)
    except Exception as exc:  # whatever went wrong: the old file goes back
        if os.path.exists(backup):
            os.replace(backup, path)
        if isinstance(exc, SwapError):
            raise
        raise SwapError(f"could not be written: {getattr(exc, 'strerror', None) or exc}") from exc
    finally:
        if os.path.exists(temp) and os.path.exists(path):
            os.remove(temp)


def _contents(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _replace(path: str, temp: str, backup: str) -> None:
    """`temp` takes the name of `path`, and the old file is called `backup`."""
    if sys.platform != "win32":
        shutil.copystat(path, temp)
        try:
            os.link(path, backup)
        except OSError:  # a disk without hard links, such as exFAT
            shutil.copy2(path, backup)
        os.replace(temp, path)
        return
    call = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW
    call.argtypes = [ctypes.c_wchar_p] * 3 + [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
    for attempt in range(8):
        if call(path, temp, backup, 0, None, None):
            return
        code = ctypes.get_last_error()
        if code not in (5, 32, 33, 1175) or attempt == 7:  # held for a moment by a virus scanner or a thumbnailer
            raise ctypes.WinError(code)
        time.sleep(0.2)
