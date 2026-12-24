# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Global properties and registration of the add-on."""

import bpy

from . import data
from . import ops
from . import ui
from . import viewer
from .ui import inspect_ui

bl_info = {
    "name": "Atomic Data Manager",
    "author": "Remington Creative, mrybrik, Claude",
    "blender": (5, 2, 0),
    "version": (1, 2, 1),
    "location": "Properties > Scene",
    "category": "Scene",
    "description": "Find, inspect and clean unused data and missing files",
    "doc_url": "https://github.com/grantwilk/atomic-data-manager",
}


class ATOMIC_PG_main(bpy.types.PropertyGroup):
    # Per category this also gets (see the loop below):
    #   <key>        toggle button of the main panel
    #   <key>_field  search field of the inspect dialog

    active_inspection: bpy.props.EnumProperty(
        items=[(c.enum, c.label, c.label) for c in data.CATEGORIES],
        default='COLLECTIONS',
    )

    stats_mode: bpy.props.EnumProperty(
        items=[
            (enum, label, label, icon, index)
            for index, (enum, label, icon) in enumerate(data.STATS_MODES)
        ],
        default='OVERVIEW',
    )

    rename_field: bpy.props.StringProperty(name="New Name")
    replace_field: bpy.props.StringProperty(name="Replacement")


for _category in data.CATEGORIES:
    ATOMIC_PG_main.__annotations__[_category.key] = bpy.props.BoolProperty(
        name=_category.label,
        description="Include {} when cleaning or nuking".format(
            _category.label.lower()),
        default=False,
    )
    ATOMIC_PG_main.__annotations__[_category.field] = \
        bpy.props.StringProperty(
            name=_category.label,
            update=inspect_ui.update_inspection,
        )


def register():
    bpy.utils.register_class(ATOMIC_PG_main)
    bpy.types.Scene.atomic = bpy.props.PointerProperty(type=ATOMIC_PG_main)
    ui.register()
    ops.register()
    viewer.register()


def unregister():
    viewer.unregister()
    ops.unregister()
    ui.unregister()
    del bpy.types.Scene.atomic
    bpy.utils.unregister_class(ATOMIC_PG_main)
