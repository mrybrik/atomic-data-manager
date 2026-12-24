# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Keeps the viewer up to date with what happens outside of it."""

import bpy
from bpy.app.handlers import persistent

from . import draw
from . import state
from . import thumbs


def _poll_changes():
    if not state.viewer_areas():
        # don't use any memory while the viewer is closed
        thumbs.clear()
        draw.free()
        return 1.0
    if state.refresh():
        state.tag_redraw()
    return 0.15 if thumbs.pump() else 0.5


@persistent
def _on_load(_filepath=None):
    state.snap.__init__()
    thumbs.clear()


@persistent
def _on_undo(_scene=None, _depsgraph=None):
    state.invalidate()


_HANDLERS = (
    (bpy.app.handlers.load_post, _on_load),
    (bpy.app.handlers.undo_post, _on_undo),
    (bpy.app.handlers.redo_post, _on_undo),
)


def register():
    for handlers, function in _HANDLERS:
        handlers.append(function)
    if not bpy.app.background:
        bpy.app.timers.register(
            _poll_changes, first_interval=0.5, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_poll_changes):
        bpy.app.timers.unregister(_poll_changes)
    for handlers, function in _HANDLERS:
        handlers.remove(function)
    thumbs.clear()
