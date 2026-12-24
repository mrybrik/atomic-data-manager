# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Miscellaneous statistics."""

import os

import bpy


def blend_size():
    """Return the size of the current blend file as text."""
    try:
        size = os.path.getsize(bpy.data.filepath)
    except OSError:
        # not saved yet, or the file is gone
        return "No Data!"

    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return "{:.1f} {}".format(size, unit)
        size /= 1024
    return "{:.1f} GB".format(size)
