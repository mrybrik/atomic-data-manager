# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""The statistics panel."""

import bpy

from .. import data
from ..stats import misc
from ..stats import missing
from ..stats import unnamed
from ..stats import unused


class ATOMIC_PT_stats_panel(bpy.types.Panel):
    """The Atomic Data Manager \"Stats for Nerds\" panel"""
    bl_idname = "ATOMIC_PT_stats_panel"
    bl_label = "Stats for Nerds"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "scene"
    bl_parent_id = "ATOMIC_PT_main_panel"

    def draw(self, context):
        layout = self.layout
        mode = context.scene.atomic.stats_mode

        row = layout.row()
        row.label(text="Categories:")
        row.prop(context.scene.atomic, "stats_mode",
                 expand=True, icon_only=True)

        box = layout.box()
        label, icon = next(
            (label, icon) for enum, label, icon in data.STATS_MODES
            if enum == mode)
        box.label(text=label, icon=icon)

        if mode == 'OVERVIEW':
            box.label(text="Blend File Size:     " + misc.blend_size())
            split = box.split()
            for categories in (data.CATEGORIES[::2], data.CATEGORIES[1::2]):
                labels, counts = split.column(), split.column()
                for category in categories:
                    labels.label(text=category.label)
                    counts.label(text=str(len(category.data)))
            return

        split = box.split()
        left, right = split.column(), split.column()

        if mode == 'OBJECTS':
            left.label(text="Total: {}".format(len(bpy.data.objects)))
            right.label(text="Unnamed: {}".format(unnamed.count_objects()))
            return

        category = data.BY_ENUM[mode]
        left.label(text="Total: {}".format(len(category.data)))
        if mode == 'IMAGES':
            images, complete = missing.known_images()
            left.label(text="Missing: {}{}".format(
                len(images), "" if complete else " (checking\u2026)"))
        right.label(text="Unused: {}".format(unused.count_shallow(category)))
        right.label(text="Unnamed: {}".format(unnamed.count(category)))


register, unregister = bpy.utils.register_classes_factory(
    (ATOMIC_PT_stats_panel,))
