# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Detection of missing external files."""

import glob
import os
import re
import threading
import time

import bpy

from .. import data

FILE_SOURCES = {'FILE', 'SEQUENCE', 'MOVIE', 'TILED'}
WAIT = 0.05    # seconds to wait for a check: enough for files on a local drive
RECHECK = 2.0  # seconds until files are checked again

version = 0    # changes with the results of known_images()
_known = {}    # {(path, source): whether the file exists}
_thread = None
_checked = 0.0  # when the last check ended
_asked = False  # for a file that isn't known yet
_drawn = 0      # version that the panels show


def uses_file(image):
    """True if the image is loaded from an external file."""
    return image.source in FILE_SOURCES \
        and bool(image.filepath) \
        and not image.packed_files \
        and not data.is_reserved(image)


def image_path(image):
    return os.path.normpath(
        bpy.path.abspath(image.filepath, library=image.library))


def _file_exists(path, source):
    # also runs in a thread: must not use any data of Blender
    if os.path.isfile(path):
        return True

    # tiles and frames are one file each: any of them will do
    folder, name = os.path.split(path)
    pattern = glob.escape(name)
    if source == 'TILED':
        pattern = pattern.replace("<UDIM>", "[0-9]" * 4) \
            .replace("<UVTILE>", "u*_v*")
    elif source == 'SEQUENCE':
        # the last number of the name is the frame
        pattern = re.sub(
            r"\d+(?=\D*$)", lambda m: "[0-9]" * len(m.group()), pattern)
    else:
        return False
    return any(
        os.path.isfile(match)
        for match in glob.iglob(os.path.join(glob.escape(folder), pattern)))


def _keys():
    return [(image, (image_path(image), image.source))
            for image in bpy.data.images if uses_file(image)]


def _check(keys):
    global version, _checked, _asked
    for key in keys:
        exists = _file_exists(*key)
        if _known.get(key) != exists:
            _known[key] = exists
            version += 1
    _checked = time.monotonic()
    if _asked:
        # files that were added meanwhile still have to be checked
        _asked = False
        version += 1


def images():
    """Images whose file doesn't exist.

    This waits for the drive, which takes seconds if it's a network drive that
    isn't connected. Use known_images() for everything that is drawn.
    """
    pairs = _keys()
    _check(dict.fromkeys(key for _image, key in pairs))
    return [image for image, key in pairs if not _known[key]]


def known_images():
    """Like images(), but checks slow drives in the background.

    Return the images that are known to be missing, and whether all files have
    been checked.
    """
    global _thread, _asked
    pairs = _keys()
    keys = {key for _image, key in pairs}
    if not _is_checking() and (
            keys - _known.keys()
            or time.monotonic() - _checked > RECHECK):
        for key in _known.keys() - keys:
            del _known[key]
        _thread = threading.Thread(
            target=_check, args=(sorted(keys, key=_known.__contains__),),
            daemon=True)
        _thread.start()
        _thread.join(WAIT)
    if _is_checking() and not bpy.app.background \
            and not bpy.app.timers.is_registered(_redraw_panels):
        bpy.app.timers.register(
            _redraw_panels, first_interval=0.2, persistent=True)

    complete = keys <= _known.keys()
    if not complete:
        _asked = True
    return [image for image, key in pairs if _known.get(key) is False], \
        complete


def file_exists(image):
    """What is known about the file of an image: True, False or None."""
    return _known.get((image_path(image), image.source))


def _is_checking():
    return _thread is not None and _thread.is_alive()


def _redraw_panels():
    """Show the results of the check while it's running, and at its end."""
    global _drawn
    again = 0.2 if _is_checking() else None
    if _drawn != version:
        _drawn = version
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'PROPERTIES':
                    area.tag_redraw()
    return again


def libraries():
    """Libraries whose file doesn't exist."""
    return [
        library for library in bpy.data.libraries
        # packed libraries don't need their file
        if not library.packed_file and not library.is_archive
        and not os.path.isfile(bpy.path.abspath(library.filepath))
    ]
