# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""The missing file dialog and its automatic display after loading."""

import bpy
from bpy.app.handlers import persistent

from .. import config
from .. import data
from ..stats import missing
from . import ui_layouts


class ATOMIC_OT_detect_missing(bpy.types.Operator):
    """Detect missing files in this project"""
    bl_idname = "atomic.detect_missing"
    bl_label = "Missing File Detection"

    images = ()
    libraries = ()

    recovery_option: bpy.props.EnumProperty(
        name="Recovery Option",
        items=[
            ('IGNORE', "Ignore Missing Files",
             "Ignore the missing files and leave them offline"),
            ('RELOAD', "Reload Missing Files",
             "Reload the missing files from their existing file paths"),
            ('REMOVE', "Remove Missing Files",
             "Remove the missing images from the project"),
            ('SEARCH', "Search for Missing Files",
             "Search for the missing files in a directory"),
            ('REPLACE', "Specify Replacement File",
             "Replace a missing file with another file"),
        ],
        default='IGNORE',
        options={'SKIP_SAVE'},
    )

    def draw(self, context):
        layout = self.layout

        if not (self.images or self.libraries):
            layout.label(text="No missing files were found!")
            ui_layouts.box_list(layout)
            layout.separator()
            return

        layout.label(text="Atomic has detected one or more missing files in "
                          "your project!")
        if self.images:
            ui_layouts.box_list(
                layout, title="Images", items=self.images,
                icon='IMAGE_DATA', columns=3)
        if self.libraries:
            ui_layouts.box_list(
                layout, title="Libraries", items=self.libraries,
                icon='LIBRARY_DATA_DIRECT', columns=3)

        layout.separator()
        layout.label(text="What would you like to do?")
        layout.prop(self, "recovery_option", text="")
        layout.separator()

    def execute(self, context):
        operator = {
            'RELOAD': bpy.ops.atomic.reload_missing,
            'REMOVE': bpy.ops.atomic.remove_missing,
            'SEARCH': bpy.ops.atomic.search_missing,
            'REPLACE': bpy.ops.atomic.replace_missing,
        }.get(self.recovery_option)
        if operator:
            operator('INVOKE_DEFAULT')
        return {'FINISHED'}

    def invoke(self, context, event):
        self.images = data.names(missing.images())
        self.libraries = data.names(missing.libraries())

        wm = context.window_manager
        if self.images or self.libraries:
            return wm.invoke_props_dialog(self, width=500)
        return wm.invoke_popup(self, width=300)


def _show_warning():
    # timers run without a window, but a dialog needs one
    windows = bpy.context.window_manager.windows
    images, complete = missing.known_images()
    if not complete:
        return 0.3  # wait for a slow drive without blocking Blender
    if windows and (images or missing.libraries()):
        with bpy.context.temp_override(window=windows[0]):
            bpy.ops.atomic.detect_missing('INVOKE_DEFAULT')
    return None


@persistent
def autodetect_missing_files(_filepath=None):
    if bpy.app.background or not config.enable_missing_file_warning():
        return
    # the window isn't ready for a dialog yet while the file is loading
    if not bpy.app.timers.is_registered(_show_warning):
        bpy.app.timers.register(_show_warning, first_interval=0.1)


def register():
    bpy.utils.register_class(ATOMIC_OT_detect_missing)
    bpy.app.handlers.load_post.append(autodetect_missing_files)


def unregister():
    bpy.app.handlers.load_post.remove(autodetect_missing_files)
    if bpy.app.timers.is_registered(_show_warning):
        bpy.app.timers.unregister(_show_warning)
    bpy.utils.unregister_class(ATOMIC_OT_detect_missing)
