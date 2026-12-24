# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Access to the add-on preferences.

The preferences are read directly instead of being mirrored in module
variables, so a change always applies immediately.
"""

import bpy

ADDON_ID = __package__


def get(name, default):
    """Return a preference, or the default if the add-on isn't enabled."""
    addon = bpy.context.preferences.addons.get(ADDON_ID)
    if addon is None or addon.preferences is None:
        return default
    return getattr(addon.preferences, name, default)


def include_fake_users():
    return get("include_fake_users", False)


def enable_missing_file_warning():
    return get("enable_missing_file_warning", True)


def enable_pie_menu_ui():
    return get("enable_pie_menu_ui", True)


def render_thumbnails():
    return get("render_thumbnails", True)
