# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""The main panel."""

import bpy

from .. import data


class ATOMIC_PT_main_panel(bpy.types.Panel):
    """The main Atomic Data Manager panel"""
    bl_label = "Atomic Data Manager"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "scene"

    def draw(self, context):
        layout = self.layout
        atom = context.scene.atomic

        row = layout.row(align=True)
        row.scale_y = 2.0
        row.operator("atomic.nuke", text="Nuke", icon='GHOST_ENABLED')
        row.operator("atomic.clean", text="Clean", icon='PARTICLEMODE')
        row.operator("atomic.undo", text="Undo", icon='LOOP_BACK')

        layout.operator("atomic.viewer_open", icon='WINDOW')

        layout.separator()

        # category toggles, alternating between two columns
        split = layout.split()
        columns = (split.column(align=True), split.column(align=True))
        for index, category in enumerate(data.CATEGORIES):
            row = columns[index % 2].split(factor=0.8, align=True)
            row.prop(atom, category.key, text=category.label,
                     icon=category.icon, toggle=True)
            row.operator("atomic.inspect_" + category.key,
                         text="", icon='VIEWZOOM')

        row = layout.row(align=True)
        row.operator("atomic.smart_select", icon='ZOOM_SELECTED')
        if len(data.selected(atom)) == len(data.CATEGORIES):
            row.operator("atomic.deselect_all", icon='RESTRICT_SELECT_ON')
        else:
            row.operator("atomic.select_all", icon='RESTRICT_SELECT_OFF')

        layout.operator("atomic.detect_missing", icon='SHADERFX',
                        text="Detect Missing Files")


register, unregister = bpy.utils.register_classes_factory(
    (ATOMIC_PT_main_panel,))
