# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""The add-on preferences and the hotkey of the pie menu."""

import bpy

from .. import config

PIE_OPERATOR = "atomic.invoke_pie_menu_ui"

_keymap_items = []


def add_hotkey():
    # there is no add-on key configuration in background mode
    keyconfig = bpy.context.window_manager.keyconfigs.addon
    if keyconfig is None or _keymap_items:
        return
    keymap = keyconfig.keymaps.new(
        name="Window", space_type='EMPTY', region_type='WINDOW')
    _keymap_items.append(
        (keymap, keymap.keymap_items.new(PIE_OPERATOR, 'D', 'PRESS')))


def remove_hotkey():
    for keymap, item in _keymap_items:
        keymap.keymap_items.remove(item)
    _keymap_items.clear()


def update_hotkey(self, context):
    if self.enable_pie_menu_ui:
        add_hotkey()
    else:
        remove_hotkey()


def update_thumbnails(self, context):
    from ..viewer import state, thumbs
    thumbs.clear()
    state.tag_redraw()


def user_hotkey(context):
    """Return the item that stores the hotkey as customized by the user."""
    keyconfig = context.window_manager.keyconfigs.user
    keymap = keyconfig.keymaps.get("Window") if keyconfig else None
    if keymap is None:
        return None
    return next(
        (i for i in keymap.keymap_items if i.idname == PIE_OPERATOR), None)


class ATOMIC_PT_preferences_panel(bpy.types.AddonPreferences):
    bl_idname = config.ADDON_ID

    enable_missing_file_warning: bpy.props.BoolProperty(
        name="Show Missing File Warning",
        description="Display a warning after loading a file if Atomic "
                    "detects missing files in your project",
        default=True,
    )

    include_fake_users: bpy.props.BoolProperty(
        name="Include Fake Users",
        description="Include data-blocks with only fake users in unused "
                    "data detection. Assets are always kept",
        default=False,
    )

    enable_pie_menu_ui: bpy.props.BoolProperty(
        name="Enable Pie Menu",
        description="Enable the Atomic pie menu UI, so you can clean "
                    "your project from anywhere",
        default=True,
        update=update_hotkey,
    )

    render_thumbnails: bpy.props.BoolProperty(
        name="Render Thumbnails",
        description="Render previews of materials, worlds, lights and "
                    "textures in the data viewer. Turn this off if it makes "
                    "Blender slow",
        default=True,
        update=update_thumbnails,
    )

    def draw(self, context):
        layout = self.layout
        split = layout.split()

        col = split.column()
        col.prop(self, "enable_missing_file_warning")
        col.prop(self, "include_fake_users")
        col.prop(self, "render_thumbnails")

        col = split.column()
        row = col.split(factor=0.55)
        row.prop(self, "enable_pie_menu_ui")
        item = user_hotkey(context) if self.enable_pie_menu_ui else None
        if item:
            row.prop(item, "type", text="", full_event=True)

        col.operator(
            "wm.url_open", text="Support Remington Creative", icon='FUND',
        ).url = "https://remingtoncreative.com/support/"


def register():
    bpy.utils.register_class(ATOMIC_PT_preferences_panel)
    if config.enable_pie_menu_ui():
        add_hotkey()


def unregister():
    remove_hotkey()
    bpy.utils.unregister_class(ATOMIC_PT_preferences_panel)
