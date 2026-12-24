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
    result = {}

    candidates = set()
    for category in categories:
        if category.key == "collections":
            result[category.key] = _unused_collections(
                user_map, include_fake_users)
        else:
            candidates.update(
                item for item in category.data
                if not is_protected(item, include_fake_users))

    # invert the map and find the data-blocks to start from
    uses = defaultdict(set)
    pending = [
        image for image in _images_in_editors() if image in candidates]
    for datablock, users in user_map.items():
        for user in users:
            uses[user].add(datablock)
        if datablock in candidates:
            if _has_hidden_user(datablock, users):
                pending.append(datablock)
        elif datablock.id_type not in OBJECT_DATA_TYPES \
                or is_protected(datablock, include_fake_users=False):
            # object data with a fake user stays, whatever the preference
            pending.append(datablock)

    # everything that can be reached from there is used
    used = set(pending)
    while pending:
        for datablock in uses[pending.pop()]:
            if datablock not in used:
                used.add(datablock)
                pending.append(datablock)

    for category in categories:
        if category.key != "collections":
            result[category.key] = [
                item for item in category.data
                if item in candidates and item not in used]

    return result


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
