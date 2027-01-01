"""The error that reading and writing picture metadata raises (image_meta, image_avif, image_svg)."""

from __future__ import annotations


class ImageMetaError(Exception):
    """The file is not a supported image, is damaged, or its metadata cannot be
    edited safely. The message is fit to show to the user."""
