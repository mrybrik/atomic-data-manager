# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Operators of the inspect dialogs.

They act on the data-block in the search field of the active inspection.
"""

import bpy

from .. import data
from ..stats import users


class InspectionOperator:
    @staticmethod
    def active(context):
        """Return the category and data-block that is being inspected."""
        atom = context.scene.atomic
        category = data.BY_ENUM[atom.active_inspection]
        return category, data.find(category, getattr(atom, category.field))

    def fail(self, message):
        self.report({'WARNING'}, message)
        return {'CANCELLED'}

    def execute(self, context):
        category, datablock = self.active(context)
        if datablock is None:
            return self.fail("Select a data-block first")
        return self.run(context.scene.atomic, category, datablock)


class ATOMIC_OT_inspection_rename(InspectionOperator, bpy.types.Operator):
    """Give this data-block a new name"""
    bl_idname = "atomic.rename"
    bl_label = "Rename Data-Block"
    bl_options = {'UNDO'}

    def draw(self, context):
        self.layout.prop(context.scene.atomic, "rename_field",
                         text="", icon='GREASEPENCIL')

    def run(self, atom, category, datablock):
        name = atom.rename_field.strip()
        if not name:
            return self.fail("Enter a name")
        if not datablock.is_editable:
            return self.fail("Linked data-blocks can't be renamed")
        datablock.name = name
        # Blender may have changed the name to keep it unique
        setattr(atom, category.field, datablock.name)
        atom.rename_field = ""
        return {'FINISHED'}

    def invoke(self, context, event):
        _category, datablock = self.active(context)
        context.scene.atomic.rename_field = datablock.name if datablock else ""
        return context.window_manager.invoke_props_dialog(self, width=200)


class ATOMIC_OT_inspection_replace(InspectionOperator, bpy.types.Operator):
    """Replace all instances of this data-block with another data-block"""
    bl_idname = "atomic.replace"
    bl_label = "Replace Data-Block"
    bl_options = {'UNDO'}

    def draw(self, context):
        atom = context.scene.atomic
        category = data.BY_ENUM[atom.active_inspection]
        self.layout.prop_search(
            atom, "replace_field", bpy.data, category.key, text="")

    def run(self, atom, category, datablock):
        if category.key == "collections":
            return self.fail("Collections can't be replaced")
        replacement = data.find(category, atom.replace_field)
        if replacement is None or replacement == datablock:
            return self.fail("Select another data-block as replacement")
        problem = users.replace_problem(datablock, replacement)
        if problem:
            return self.fail(problem)
        datablock.user_remap(replacement)
        setattr(atom, category.field, replacement.name)
        atom.replace_field = ""
        return {'FINISHED'}

    def invoke(self, context, event):
        context.scene.atomic.replace_field = ""
        return context.window_manager.invoke_props_dialog(self, width=200)


class ATOMIC_OT_inspection_toggle_fake_user(
        InspectionOperator, bpy.types.Operator):
    """Save this data-block even if it has no users"""
    bl_idname = "atomic.toggle_fake_user"
    bl_label = "Toggle Fake User"
    bl_options = {'UNDO'}

    def run(self, atom, category, datablock):
        if not datablock.is_editable:
            return self.fail("Linked data-blocks can't have a fake user")
        datablock.use_fake_user = not datablock.use_fake_user
        return {'FINISHED'}


class ATOMIC_OT_inspection_duplicate(InspectionOperator, bpy.types.Operator):
    """Make an exact copy of this data-block"""
    bl_idname = "atomic.inspection_duplicate"
    bl_label = "Duplicate Data-Block"
    bl_options = {'UNDO'}

    def run(self, atom, category, datablock):
        if data.is_reserved(datablock):
            return self.fail("This image can't be duplicated")
        copy = datablock.copy()
        if category.key == "collections":
            bpy.context.scene.collection.children.link(copy)
        setattr(atom, category.field, copy.name)
        return {'FINISHED'}


class ATOMIC_OT_inspection_delete(InspectionOperator, bpy.types.Operator):
    """Forcibly remove this data-block from the project"""
    bl_idname = "atomic.inspection_delete"
    bl_label = "Delete Data-Block"
    bl_options = {'UNDO'}

    def run(self, atom, category, datablock):
        if data.is_reserved(datablock):
            return self.fail("This image can't be removed")
        data.remove([datablock])
        setattr(atom, category.field, "")
        return {'FINISHED'}


register, unregister = bpy.utils.register_classes_factory((
    ATOMIC_OT_inspection_rename,
    ATOMIC_OT_inspection_replace,
    ATOMIC_OT_inspection_toggle_fake_user,
    ATOMIC_OT_inspection_duplicate,
    ATOMIC_OT_inspection_delete,
))
