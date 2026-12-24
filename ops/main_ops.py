# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Operators of the main panel."""

import bpy

from .. import data
from ..stats import unused
from ..ui import ui_layouts


class RemoveDialog:
    """Lists the data-blocks to remove and removes them once confirmed.

    Subclasses define which data-blocks these are.
    """

    # filled in invoke(); names only, as references to data-blocks could
    # become invalid while the dialog is open
    listing = ()

    def categories(self, context):
        raise NotImplementedError

    def collect(self, context):
        """Return {category key: [data-blocks]}."""
        raise NotImplementedError

    def draw(self, context):
        layout = self.layout
        layout.label(text="Remove the following data-blocks?")

        if not self.listing:
            ui_layouts.box_list(layout)
        for title, names, icon in self.listing:
            ui_layouts.box_list(layout, title=title, items=names, icon=icon)

        layout.separator()

    def invoke(self, context, event):
        found = self.collect(context)
        self.listing = [
            (c.label, data.names(found[c.key]), c.list_icon)
            for c in self.categories(context)]
        return context.window_manager.invoke_props_dialog(
            self, confirm_text="Remove")

    def execute(self, context):
        # one removal for all, so the order of the categories is irrelevant
        found = self.collect(context)
        count = data.remove(
            item for items in found.values() for item in items)
        self.report({'INFO'}, "Removed {} data-block(s)".format(count))
        return {'FINISHED'}


class NukeDialog(RemoveDialog):
    def collect(self, context):
        return {c.key: data.removable(c) for c in self.categories(context)}


class CleanDialog(RemoveDialog):
    def collect(self, context):
        return unused.find_unused(self.categories(context))


class SelectedCategories:
    def categories(self, context):
        return data.selected(context.scene.atomic)

    def execute(self, context):
        result = super().execute(context)
        set_selection(context, ())
        return result


def set_selection(context, keys):
    atom = context.scene.atomic
    for category in data.CATEGORIES:
        setattr(atom, category.key, category.key in keys)


class ATOMIC_OT_nuke(SelectedCategories, NukeDialog, bpy.types.Operator):
    """Remove all data-blocks from the selected categories"""
    bl_idname = "atomic.nuke"
    bl_label = "CAUTION!"
    bl_options = {'UNDO'}


class ATOMIC_OT_clean(SelectedCategories, CleanDialog, bpy.types.Operator):
    """Remove all unused data-blocks from the selected categories"""
    bl_idname = "atomic.clean"
    bl_label = "Clean"
    bl_options = {'UNDO'}


class ATOMIC_OT_undo(bpy.types.Operator):
    """Undo the previous action"""
    bl_idname = "atomic.undo"
    bl_label = "Undo"

    @classmethod
    def poll(cls, context):
        return bpy.ops.ed.undo.poll()

    def execute(self, context):
        bpy.ops.ed.undo()
        return {'FINISHED'}


class ATOMIC_OT_smart_select(bpy.types.Operator):
    """Auto-select categories with unused data"""
    bl_idname = "atomic.smart_select"
    bl_label = "Smart Select"

    def execute(self, context):
        found = unused.find_unused()
        set_selection(context, {key for key, items in found.items() if items})
        return {'FINISHED'}


class ATOMIC_OT_select_all(bpy.types.Operator):
    """Select all categories"""
    bl_idname = "atomic.select_all"
    bl_label = "Select All"

    def execute(self, context):
        set_selection(context, {c.key for c in data.CATEGORIES})
        return {'FINISHED'}


class ATOMIC_OT_deselect_all(bpy.types.Operator):
    """Deselect all categories"""
    bl_idname = "atomic.deselect_all"
    bl_label = "Deselect All"

    def execute(self, context):
        set_selection(context, ())
        return {'FINISHED'}


register, unregister = bpy.utils.register_classes_factory((
    ATOMIC_OT_nuke,
    ATOMIC_OT_clean,
    ATOMIC_OT_undo,
    ATOMIC_OT_smart_select,
    ATOMIC_OT_select_all,
    ATOMIC_OT_deselect_all,
))
