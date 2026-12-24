# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Detection of missing external files."""

import glob
import os
import re

import bpy

from .. import data

FILE_SOURCES = {'FILE', 'SEQUENCE', 'MOVIE', 'TILED'}


def uses_file(image):
    """True if the image is loaded from an external file."""
    return image.source in FILE_SOURCES \
        and bool(image.filepath) \
        and not image.packed_files \
        and not data.is_reserved(image)


def image_path(image):
    return os.path.normpath(
        bpy.path.abspath(image.filepath, library=image.library))


def _image_exists(image):
    path = image_path(image)
    if os.path.isfile(path):
        return True

    # tiles and frames are one file each: any of them will do
    folder, name = os.path.split(path)
    pattern = glob.escape(name)
    if image.source == 'TILED':
        pattern = pattern.replace("<UDIM>", "[0-9]" * 4) \
            .replace("<UVTILE>", "u*_v*")
    elif image.source == 'SEQUENCE':
        # the last number of the name is the frame
        pattern = re.sub(
            r"\d+(?=\D*$)", lambda m: "[0-9]" * len(m.group()), pattern)
    else:
        return False
    return any(
        os.path.isfile(match)
        for match in glob.iglob(os.path.join(glob.escape(folder), pattern)))


def images():
    """Images whose file doesn't exist."""
    return [image for image in bpy.data.images
            if uses_file(image) and not _image_exists(image)]


def libraries():
    """Libraries whose file doesn't exist."""
    return [
        library for library in bpy.data.libraries
        # packed libraries don't need their file
        if not library.packed_file and not library.is_archive
        and not os.path.isfile(bpy.path.abspath(library.filepath))
    ]
