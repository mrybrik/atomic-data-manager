# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""The inspect dialogs: atomic.inspect_<category> for each category."""

import bpy

from .. import data
from ..stats import users
from . import ui_layouts

# Finding the users is too slow to be done on every redraw of a dialog, so
# it's only done if this has been set.
_needs_update = False


def update_inspection(self, context):
    global _needs_update
    _needs_update = True


class InspectDialog:
    category = None
    sections = ()

    def draw(self, context):
        global _needs_update
        atom = context.scene.atomic
        layout = self.layout

        ui_layouts.inspect_header(layout, atom, self.category)

        if _needs_update:
            self.sections = users.sections(
                self.category,
                data.find(self.category, getattr(atom, self.category.field)))
            _needs_update = False

        for title, items in self.sections:
            ui_layouts.box_list(layout, title=title, items=items)

        layout.separator()

    def execute(self, context):
        return {'FINISHED'}

    def invoke(self, context, event):
        context.scene.atomic.active_inspection = self.category.enum
        update_inspection(self, context)
        return context.window_manager.invoke_props_dialog(self)


classes = [
    type(
        "ATOMIC_OT_inspect_" + _category.key,
        (InspectDialog, bpy.types.Operator),
        {
            "__doc__": "Show where {} are used".format(
                _category.label.lower())
            if _category.key != "collections"
            else "Show what collections contain",
            "bl_idname": "atomic.inspect_" + _category.key,
            "bl_label": "Inspect " + _category.label,
            "category": _category,
        },
    )
    for _category in data.CATEGORIES
]

register, unregister = bpy.utils.register_classes_factory(classes)
