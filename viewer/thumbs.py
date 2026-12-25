# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Thumbnails of data-blocks.

They are kept in memory only. Previews that have to be rendered for this are
removed from the data-blocks again, as they'd make the blend file larger.
"""

import time

import bpy
import gpu
import numpy
from gpu_extras.presets import draw_texture_2d

from .. import config
from ..stats import missing
from . import draw
from . import meshes
from . import state

SIZE = 256
BUDGET = 0.06  # seconds per redraw to make thumbnails
ATTEMPTS = 4
RENDERED = {'MATERIAL', 'WORLD', 'LIGHT', 'TEXTURE'}

_textures = {}   # {uid: texture, or None if there is no thumbnail}
_pixels = {}     # {uid: pixels that still have to become a texture}
_requested = []  # data-blocks without a thumbnail in the current redraw
_wanted = []     # uids of the data-blocks to render a preview of
_attempts = {}   # {uid: number of failed attempts to render a preview}
_rendering = None  # (uid, category key) of the one being rendered
_files = None    # collection of the previews of image files


def clear():
    global _files
    _textures.clear()
    _pixels.clear()
    _wanted.clear()
    _requested.clear()
    _attempts.clear()
    if _files is not None:
        bpy.utils.previews.remove(_files)
        _files = None


def forget(uids):
    for uid in uids:
        _textures.pop(uid, None)


def _preview_pixels(preview):
    if preview is None:
        return None
    width, height = preview.image_size
    if not width or not height:
        return None
    pixels = numpy.empty(width * height * 4, numpy.float32)
    preview.image_pixels_float.foreach_get(pixels)
    if not pixels.any():
        return None
    return pixels.reshape(height, width, 4)


def _file_texture(image):
    global _files
    import bpy.utils.previews
    if _files is None:
        _files = bpy.utils.previews.new()
    path = missing.image_path(image)
    if path not in _files:
        _files.load(path, path, 'IMAGE')
    pixels = _preview_pixels(_files[path])
    return None if pixels is None else draw.make_texture(pixels)


def _image_texture(image):
    """Scale an image down on the GPU."""
    source = gpu.texture.from_image(image)
    scale = min(SIZE / max(source.width, source.height), 1.0)
    width = max(round(source.width * scale), 1)
    height = max(round(source.height * scale), 1)
    texture = gpu.types.GPUTexture((width, height), format='RGBA8')
    try:
        with gpu.types.GPUFrameBuffer(color_slots=texture).bind():
            with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
                gpu.state.viewport_set(0, 0, width, height)
                gpu.state.scissor_set(0, 0, width, height)
                gpu.matrix.load_identity()
                gpu.matrix.load_projection_matrix(
                    draw.pixel_matrix(width, height))
                gpu.state.blend_set('NONE')
                draw_texture_2d(
                    source, (0, 0), width, height,
                    is_scene_linear_with_rec709_srgb_target=True)
    finally:
        image.gl_free()
    return texture


def _make(item):
    if item.id_type == 'MESH':
        return meshes.render(item)
    if item.id_type == 'IMAGE':
        if missing.uses_file(item) and not item.is_dirty \
                and item.source != 'TILED':
            # don't wait for a drive that isn't connected
            return _file_texture(item) if missing.file_exists(item) else None
        if item.source in {'GENERATED', 'FILE'}:
            return _image_texture(item)
        return None
    pixels = _preview_pixels(item.preview)
    if pixels is not None:
        return draw.make_texture(pixels)
    if item.id_type in RENDERED and config.render_thumbnails() \
            and item.session_uid not in _wanted:
        _wanted.append(item.session_uid)
    return None


def get(uid):
    """Return (texture or None, whether it's known) of a data-block."""
    return _textures.get(uid), uid in _textures


def request(item):
    """Ask for a thumbnail, which is made after the redraw."""
    _requested.append(item)


def make_requested():
    """Make some of the thumbnails that were missing in a redraw.

    This has to happen after everything is drawn, as drawing to an image
    changes the state of the GPU. Return whether another redraw is needed.
    """
    if not _requested:
        return False
    viewport = gpu.state.viewport_get()
    scissor = gpu.state.scissor_get()
    end = time.perf_counter() + BUDGET
    made = False
    for item in _requested:
        uid = item.session_uid
        if item.id_type == 'IMAGE' and missing.uses_file(item) \
                and missing.file_exists(item) is None:
            continue  # the viewer is redrawn when the file has been checked
        made = True
        try:
            if uid in _pixels:
                _textures[uid] = draw.make_texture(_pixels.pop(uid))
            else:
                _textures[uid] = _make(item)
        except (RuntimeError, ValueError, KeyError) as error:
            print("Atomic: no thumbnail of {}: {}".format(item.name, error))
            _textures[uid] = None
        if time.perf_counter() > end:
            break
    # don't keep references, as the data may be gone until the next redraw
    _requested.clear()
    gpu.state.viewport_set(*viewport)
    gpu.state.scissor_set(*scissor)
    return made


def _finish():
    """Take the preview that has been rendered from its data-block."""
    global _rendering
    uid, key = _rendering
    _rendering = None
    item = next((i for i in getattr(bpy.data, key)
                 if i.session_uid == uid), None)
    if item is None or item.preview is None:
        return
    pixels = _preview_pixels(item.preview)
    item.preview.image_size = (0, 0)
    item.preview.icon_size = (0, 0)
    if pixels is None:
        # Blender cancels the job if something else needs a preview
        _attempts[uid] = _attempts.get(uid, 0) + 1
        if _attempts[uid] < ATTEMPTS:
            _wanted.append(uid)
    else:
        _pixels[uid] = pixels
        _textures.pop(uid, None)
        state.tag_redraw()


def pump():
    """Render previews, one after another. Return whether there are more."""
    global _rendering
    if not _rendering and not _wanted:
        return False
    # memory of a preview must not be touched while it's being rendered
    if bpy.app.is_job_running('RENDER_PREVIEW') \
            or bpy.app.is_job_running('RENDER'):
        return True
    if _rendering:
        _finish()
    while _wanted:
        uid = _wanted.pop(0)
        item = state.find(uid)
        if item is None:
            # of another category: ask for it again when it's shown
            _textures.pop(uid, None)
            continue
        if item.library is not None:
            continue
        window = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=window):
            item.asset_generate_preview()
        _rendering = (item.session_uid, state.category().key)
        break
    return True
