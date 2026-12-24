# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Operators to recover missing files."""

import os

import bpy

from .. import data
from ..stats import missing
from ..ui import ui_layouts


def reload_files():
    """Reload images and libraries from their files."""
    for image in bpy.data.images:
        # reloading a painted image would discard the unsaved changes
        if missing.uses_file(image) and not image.is_dirty:
            image.reload()

    # reloading replaces data-blocks, so don't hold on to the libraries
    for name in [library.name for library in bpy.data.libraries
                 if not library.is_archive and not library.packed_file]:
        library = bpy.data.libraries.get(name)
        if library is None or library.parent:
            continue  # indirect libraries are reloaded by their parent
        try:
            library.reload()
        except RuntimeError as error:
            print("Atomic: can't reload {}: {}".format(name, error))


class ATOMIC_OT_reload_missing(bpy.types.Operator):
    """Reload missing files"""
    bl_idname = "atomic.reload_missing"
    bl_label = "Reload Missing Files"
    bl_options = {'UNDO'}

    def execute(self, context):
        reload_files()
        if not bpy.app.background:
            bpy.ops.atomic.reload_report('INVOKE_DEFAULT')
        return {'FINISHED'}


class ATOMIC_OT_reload_report(bpy.types.Operator):
    """Reload report for missing files"""
    bl_idname = "atomic.reload_report"
    bl_label = "Missing File Reload Report"

    images = ()
    libraries = ()

    def draw(self, context):
        layout = self.layout
        if self.images or self.libraries:
            layout.label(text="Atomic was unable to find the following files:")
            if self.images:
                ui_layouts.box_list(
                    layout, title="Images", items=self.images,
                    icon='IMAGE_DATA')
            if self.libraries:
                ui_layouts.box_list(
                    layout, title="Libraries", items=self.libraries,
                    icon='LIBRARY_DATA_DIRECT')
        else:
            layout.label(text="All files successfully reloaded!")
        layout.separator()

    def execute(self, context):
        return {'FINISHED'}

    def invoke(self, context, event):
        self.images = data.names(missing.images())
        self.libraries = data.names(missing.libraries())
        return context.window_manager.invoke_props_dialog(self)


class ATOMIC_OT_remove_missing(bpy.types.Operator):
    """Remove all images with missing files from this project"""
    bl_idname = "atomic.remove_missing"
    bl_label = "Remove Missing Files"
    bl_options = {'UNDO'}

    images = ()
    has_libraries = False

    def draw(self, context):
        layout = self.layout
        layout.label(text="Remove the following data-blocks?")
        ui_layouts.box_list(layout, items=self.images, icon='IMAGE_DATA')
        if self.has_libraries:
            layout.label(text="Missing libraries won't be removed", icon='INFO')
        layout.separator()

    def execute(self, context):
        count = data.remove(missing.images())
        self.report({'INFO'}, "Removed {} image(s)".format(count))
        return {'FINISHED'}

    def invoke(self, context, event):
        self.images = data.names(missing.images())
        self.has_libraries = bool(missing.libraries())
        return context.window_manager.invoke_props_dialog(
            self, confirm_text="Remove")


class ATOMIC_OT_search_missing(bpy.types.Operator):
    """Search a directory and its subdirectories for the missing files"""
    bl_idname = "atomic.search_missing"
    bl_label = "Search for Missing Files"
    bl_options = {'UNDO'}

    directory: bpy.props.StringProperty(subtype='DIR_PATH')
    filter_folder: bpy.props.BoolProperty(default=True, options={'HIDDEN'})

    def execute(self, context):
        directory = bpy.path.abspath(self.directory)
        if not os.path.isdir(directory):
            self.report({'ERROR'}, "Select a directory")
            return {'CANCELLED'}

        wanted = {}
        for item in missing.images() + missing.libraries():
            if item.library is None:  # paths in libraries can't be changed
                name = bpy.path.basename(item.filepath)
                wanted.setdefault(name.casefold(), []).append(item)

        found = {}
        for folder, _folders, files in os.walk(directory):
            for name in files:
                if name.casefold() in wanted:
                    found.setdefault(
                        name.casefold(), os.path.join(folder, name))
            if len(found) == len(wanted):
                break

        count = 0
        for key, path in found.items():
            for item in wanted[key]:
                item.filepath = path
                count += 1
        if count:
            reload_files()

        self.report({'INFO'}, "Found {} missing file(s), {} left".format(
            count, len(missing.images()) + len(missing.libraries())))
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


# Blender requires a reference to the texts of dynamic enums
_replace_items = []


def _missing_items(self, context):
    _replace_items[:] = [
        ("{}:{}".format(kind, item.session_uid), item.name, item.filepath,
         icon, index)
        for index, (kind, item, icon) in enumerate(
            [('IMAGE', image, 'IMAGE_DATA') for image in missing.images()
             if image.library is None] +
            [('LIBRARY', library, 'LIBRARY_DATA_DIRECT')
             for library in missing.libraries()])
    ] or [('NONE', "No missing files", "")]
    return _replace_items


class ATOMIC_OT_replace_missing(bpy.types.Operator):
    """Replace a missing file with another file"""
    bl_idname = "atomic.replace_missing"
    bl_label = "Replace Missing File"
    bl_options = {'UNDO'}

    target: bpy.props.EnumProperty(
        name="Missing File",
        description="The missing file to replace with the selected file",
        items=_missing_items,
    )
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_image: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    filter_movie: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    filter_blender: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    filter_folder: bpy.props.BoolProperty(default=True, options={'HIDDEN'})

    def draw(self, context):
        layout = self.layout
        layout.label(text="Missing File:")
        layout.prop(self, "target", text="")

    def execute(self, context):
        path = bpy.path.abspath(self.filepath)
        if not os.path.isfile(path):
            self.report({'ERROR'}, "Select a file")
            return {'CANCELLED'}

        kind, _, uid = self.target.partition(":")
        datablocks = {
            'IMAGE': bpy.data.images, 'LIBRARY': bpy.data.libraries,
        }.get(kind, ())
        item = next(
            (i for i in datablocks if str(i.session_uid) == uid), None)
        if item is None:
            self.report({'WARNING'}, "There is no missing file to replace")
            return {'CANCELLED'}

        is_blend = path.lower().endswith(".blend")
        if is_blend != (kind == 'LIBRARY'):
            self.report({'ERROR'}, "The file is of the wrong type")
            return {'CANCELLED'}

        item.filepath = path
        name = item.name
        reload_files()
        self.report({'INFO'}, "Replaced {}, {} missing file(s) left".format(
            name, len(missing.images()) + len(missing.libraries())))
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


register, unregister = bpy.utils.register_classes_factory((
    ATOMIC_OT_reload_missing,
    ATOMIC_OT_reload_report,
    ATOMIC_OT_search_missing,
    ATOMIC_OT_replace_missing,
    ATOMIC_OT_remove_missing,
))
