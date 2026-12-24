# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Layouts that are shared by several dialogs."""

import bpy

from .. import data

# a dialog with thousands of labels would be slow and larger than the screen
MAX_ITEMS = 80


def box_list(layout, title=None, items=(), columns=2, icon='NONE'):
    """Draw an optional title and a box with a list of items.

    An item is either a text or a tuple of a text and its icon.
    """
    layout.separator()
    if title is not None:
        layout.label(text=title)

    box = layout.box()
    if not items:
        row = box.row()
        row.enabled = False
        row.label(text="none")
        return

    flow = box.column_flow(columns=columns)
    for item in items[:MAX_ITEMS]:
        text, item_icon = (item, icon) if isinstance(item, str) else item
        flow.label(text=text, icon=item_icon, translate=False)
    if len(items) > MAX_ITEMS:
        box.label(text="and {} more".format(len(items) - MAX_ITEMS))


def inspect_header(layout, atom, category):
    """Draw the search field and the buttons of an inspect dialog."""
    row = layout.box().row()
    row.split().prop_search(
        atom, category.field, bpy.data, category.key, text="")

    datablock = data.find(category, getattr(atom, category.field))
    row = row.split().row(align=True)
    row.enabled = datablock is not None

    # collections can't be replaced, and always have a user in practice
    is_collection = category.key == "collections"

    if not is_collection:
        fake_user = datablock is not None and datablock.use_fake_user
        row.operator(
            "atomic.toggle_fake_user", text="",
            icon='FAKE_USER_ON' if fake_user else 'FAKE_USER_OFF',
            depress=fake_user)
    row.operator("atomic.inspection_duplicate", text="", icon='DUPLICATE')
    if not is_collection:
        row.operator("atomic.replace", text="", icon='UV_SYNC_SELECT')
    row.operator("atomic.rename", text="", icon='GREASEPENCIL')
    row.operator("atomic.inspection_delete", text="", icon='TRASH')
