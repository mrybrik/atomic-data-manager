# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Operators that don't depend on the selection in the main panel.

They are used by the pie menus: atomic.nuke_all, atomic.clean_all, and
atomic.nuke_<category> and atomic.clean_<category> for each category.
"""

import bpy

from .. import config
from .. import data
from .main_ops import CleanDialog
from .main_ops import NukeDialog


class ATOMIC_OT_invoke_pie_menu_ui(bpy.types.Operator):
    """Open the Atomic pie menu"""
    bl_idname = "atomic.invoke_pie_menu_ui"
    bl_label = "Invoke Pie Menu UI"

    def execute(self, context):
        if not config.enable_pie_menu_ui():
            return {'PASS_THROUGH'}
        bpy.ops.wm.call_menu_pie('INVOKE_DEFAULT', name="ATOMIC_MT_main_pie")
        return {'FINISHED'}


def _make_operator(action, dialog, suffix, label, description, categories):
    return type(
        "ATOMIC_OT_{}_{}".format(action, suffix),
        (dialog, bpy.types.Operator),
        {
            "__doc__": description,
            "bl_idname": "atomic.{}_{}".format(action, suffix),
            "bl_label": label,
            "bl_options": {'UNDO'},
            "categories": lambda self, context: categories,
        },
    )


classes = [
    ATOMIC_OT_invoke_pie_menu_ui,
    _make_operator(
        "nuke", NukeDialog, "all", "CAUTION!",
        "Remove all data-blocks from all categories", data.CATEGORIES),
    _make_operator(
        "clean", CleanDialog, "all", "Clean All",
        "Remove all unused data-blocks from all categories",
        data.CATEGORIES),
    _make_operator(
        "clean", CleanDialog, "viewer", "Clean All",
        "Remove all unused data-blocks, including meshes",
        data.VIEWER_CATEGORIES),
]

for _category in data.CATEGORIES:
    classes.append(_make_operator(
        "nuke", NukeDialog, _category.key,
        "Nuke " + _category.label,
        "Remove all {} from this project".format(_category.label.lower()),
        (_category,)))

for _category in data.VIEWER_CATEGORIES:
    classes.append(_make_operator(
        "clean", CleanDialog, _category.key,
        "Clean " + _category.label,
        "Remove all unused {} from this project".format(
            _category.label.lower()),
        (_category,)))

register, unregister = bpy.utils.register_classes_factory(classes)
