# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Detection of unused data-blocks.

Blender itself reports which data-block uses which (bpy.data.user_map()), so
every kind of usage counts: Geometry Nodes, the compositor of every scene,
light nodes, image empties, brushes, instancing, custom properties, etc.
"""

from collections import defaultdict

import bpy

from .. import config
from .. import data

# Object data isn't managed by Atomic and only counts as a user if something
# uses it: a material on a mesh that no object uses is unused.
OBJECT_DATA_TYPES = {
    'MESH', 'CURVE', 'CURVES', 'META', 'POINTCLOUD', 'VOLUME',
    'GREASEPENCIL', 'GREASEPENCIL_V3', 'KEY',
}


def is_protected(datablock, include_fake_users):
    """True if a data-block has to be kept even if nothing uses it."""
    if data.is_reserved(datablock) or datablock.asset_data:
        return True
    return datablock.use_fake_user and not include_fake_users


def _images_in_editors():
    # bpy.data.user_map() doesn't include what is open in the editors
    return {
        space.image
        for screen in bpy.data.screens
        for area in screen.areas
        for space in area.spaces
        if space.type == 'IMAGE_EDITOR' and space.image
    }


def _has_hidden_user(datablock, users):
    # Blender counts a user that user_map() doesn't know: play safe
    return not users and \
        datablock.users - int(datablock.use_fake_user) > 0


def _scene_collections():
    # collections that scenes use for something else than their contents
    for scene in bpy.data.scenes:
        rigidbody = scene.rigidbody_world
        if rigidbody:
            yield rigidbody.collection
            yield rigidbody.constraints
        for view_layer in scene.view_layers:
            for lineset in view_layer.freestyle_settings.linesets:
                yield lineset.collection


def _unused_collections(user_map, include_fake_users):
    in_use = set(_scene_collections())
    return [
        collection for collection in bpy.data.collections
        if not collection.objects
        and not collection.children
        and collection not in in_use
        and not collection.is_library_indirect
        and not collection.override_library
        and not is_protected(collection, include_fake_users)
        # being in a scene or in another collection isn't a use
        and all(user.id_type in {'SCENE', 'COLLECTION'}
                for user in user_map.get(collection, ()))
    ]


def _unused_items(candidates, user_map):
    """Return the candidates that nothing but other candidates use.

    Follows the users of the candidates only, so the time it takes depends on
    their number and not on the size of the project.
    """
    used = {item for item in _images_in_editors() if item in candidates}
    uses = defaultdict(list)  # {user that may be unused: what it uses}
    pending = list(candidates)
    seen = set(candidates)

    while pending:
        item = pending.pop()
        users = user_map.get(item, ())
        if item in candidates and _has_hidden_user(item, users):
            used.add(item)
        for user in users:
            # object data with a fake user stays, whatever the preference
            if user in candidates or (
                    user.id_type in OBJECT_DATA_TYPES
                    and not is_protected(user, include_fake_users=False)):
                uses[user].append(item)
                if user not in seen:
                    seen.add(user)
                    pending.append(user)
            else:
                used.add(item)

    # what is used by something that is used, is used too
    pending = list(used)
    while pending:
        for item in uses.get(pending.pop(), ()):
            if item not in used:
                used.add(item)
                pending.append(item)
    return candidates - used


def find_unused(categories=data.CATEGORIES, user_map=None):
    """Return {category key: [unused data-blocks]}.

    Data that is only used by other unused data of the given categories is
    unused as well. Data of the categories that aren't given always counts
    as used, because it's going to stay in the project. The user map can be
    given to save time if several searches are made.
    """
    include_fake_users = config.include_fake_users()
    if user_map is None:
        user_map = bpy.data.user_map()

    unused = _unused_items({
        item for category in categories if category.key != "collections"
        for item in category.data
        if not is_protected(item, include_fake_users)}, user_map)
    return {
        category.key: _unused_collections(user_map, include_fake_users)
        if category.key == "collections"
        else [item for item in category.data if item in unused]
        for category in categories}


def count_shallow(category):
    """Number of data-blocks without direct users.

    May be incomplete, but is fast enough to be used while drawing.
    """
    if category.key == "collections":
        return sum(1 for collection in bpy.data.collections
                   if not (collection.objects or collection.children))

    include_fake_users = config.include_fake_users()
    return sum(
        1 for item in category.data
        if item.users == int(item.use_fake_user)
        and not is_protected(item, include_fake_users))
