# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""The pie menus."""

import bpy

from .. import data


class ATOMIC_MT_main_pie(bpy.types.Menu):
    bl_idname = "ATOMIC_MT_main_pie"
    bl_label = "Atomic Data Manager"

    def draw(self, context):
        pie = self.layout.menu_pie()
        pie.operator("atomic.nuke_all", text="Nuke All", icon='GHOST_ENABLED')
        pie.operator("atomic.clean_all", text="Clean All", icon='PARTICLEMODE')
        pie.operator("atomic.detect_missing", text="Detect Missing Files",
                     icon='SHADERFX')
        for action, icon in (("inspect", 'VIEWZOOM'),
                             ("nuke", 'GHOST_ENABLED'),
                             ("clean", 'PARTICLEMODE')):
            pie.operator("wm.call_menu_pie", text=action.title(), icon=icon) \
                .name = "ATOMIC_MT_{}_pie".format(action)
        pie.operator("atomic.viewer_open", text="Data Viewer", icon='WINDOW')


# order of the categories around the pie
_PIE_ORDER = (
    "node_groups", "materials", "worlds", "collections",
    "lights", "images", "textures", "particles",
)


def _make_pie(action):
    def draw(self, context):
        pie = self.layout.menu_pie()
        for key in _PIE_ORDER:
            pie.operator("atomic.{}_{}".format(action, key),
                         icon=data.BY_KEY[key].icon)

    name = "ATOMIC_MT_{}_pie".format(action)
    return type(name, (bpy.types.Menu,), {
        "bl_idname": name,
        "bl_label": "Atomic " + action.title(),
        "draw": draw,
    })


register, unregister = bpy.utils.register_classes_factory((
    ATOMIC_MT_main_pie,
    _make_pie("nuke"),
    _make_pie("clean"),
    _make_pie("inspect"),
))
