# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Lists where a data-block is used, for the inspect dialogs."""

import bpy

from .. import data
from .unused import OBJECT_DATA_TYPES

# Users of these types are followed further up, e.g. an image in a node group
# is also listed as used by the materials that use the node group.
_FOLLOW = OBJECT_DATA_TYPES | {'NODETREE', 'PARTICLE'}

OBJECT_ICONS = {
    'ARMATURE': 'OUTLINER_OB_ARMATURE',
    'CAMERA': 'OUTLINER_OB_CAMERA',
    'CURVE': 'OUTLINER_OB_CURVE',
    'CURVES': 'OUTLINER_OB_CURVES',
    'EMPTY': 'OUTLINER_OB_EMPTY',
    'FONT': 'OUTLINER_OB_FONT',
    'GREASEPENCIL': 'OUTLINER_OB_GREASEPENCIL',
    'LATTICE': 'OUTLINER_OB_LATTICE',
    'LIGHT': 'OUTLINER_OB_LIGHT',
    'LIGHT_PROBE': 'OUTLINER_OB_LIGHTPROBE',
    'MESH': 'OUTLINER_OB_MESH',
    'META': 'OUTLINER_OB_META',
    'POINTCLOUD': 'OUTLINER_OB_POINTCLOUD',
    'SPEAKER': 'OUTLINER_OB_SPEAKER',
    'SURFACE': 'OUTLINER_OB_SURFACE',
    'VOLUME': 'OUTLINER_OB_VOLUME',
}

# title and ID type of the sections of each inspect dialog; all other users
# end up in an extra section
_SECTIONS = {
    "images": (
        ("Compositors", 'COMPOSITOR', 'NODE_COMPOSITING'),
        ("Materials", 'MATERIAL', 'MATERIAL'),
        ("Node Groups", 'NODETREE', 'NODETREE'),
        ("Textures", 'TEXTURE', 'TEXTURE'),
        ("Worlds", 'WORLD', 'WORLD'),
    ),
    "lights": (
        ("Light Objects", 'OBJECT', None),
    ),
    "materials": (
        ("Objects", 'OBJECT', None),
        ("Node Groups", 'NODETREE', 'NODETREE'),
    ),
    "meshes": (
        ("Objects", 'OBJECT', None),
    ),
    "node_groups": (
        ("Compositors", 'COMPOSITOR', 'NODE_COMPOSITING'),
        ("Materials", 'MATERIAL', 'MATERIAL'),
        ("Node Groups", 'NODETREE', 'NODETREE'),
        ("Objects", 'OBJECT', None),
        ("Textures", 'TEXTURE', 'TEXTURE'),
        ("Worlds", 'WORLD', 'WORLD'),
    ),
    "particles": (
        ("Objects", 'OBJECT', None),
    ),
    "textures": (
        ("Brushes", 'BRUSH', 'BRUSH_DATA'),
        ("Compositors", 'COMPOSITOR', 'NODE_COMPOSITING'),
        ("Node Groups", 'NODETREE', 'NODETREE'),
        ("Particles", 'PARTICLE', 'PARTICLES'),
        ("Objects", 'OBJECT', None),
    ),
    "worlds": (
        ("Scenes", 'SCENE', 'SCENE_DATA'),
    ),
}


def all_users(datablock, user_map=None):
    """Return {user: section type} of direct and indirect users."""
    if user_map is None:
        user_map = bpy.data.user_map()
    found = {}
    pending = [datablock]

    while pending:
        current = pending.pop()
        in_compositor = current.id_type == 'NODETREE' \
            and current.type == 'COMPOSITING'
        for user in user_map.get(current, ()):
            kind = user.id_type
            if kind == 'SCENE' and in_compositor:
                kind = 'COMPOSITOR'
            if user == datablock or \
                    (user in found and kind != 'COMPOSITOR'):
                continue
            is_new = user not in found
            found[user] = kind
            if is_new and kind in _FOLLOW:
                pending.append(user)

    # object data is only of interest if it isn't used by an object
    return {
        user: kind for user, kind in found.items()
        if kind not in OBJECT_DATA_TYPES or not user_map.get(user)
    }


def using_objects(datablocks):
    """Objects that use any of the data-blocks directly or indirectly."""
    user_map = bpy.data.user_map()
    # an image is used by an object through its materials
    pending, seen, objects = list(datablocks), set(), set()
    while pending:
        for user, kind in all_users(pending.pop(), user_map).items():
            if user in seen:
                continue
            seen.add(user)
            if kind == 'OBJECT':
                objects.add(user)
            elif kind in {'MATERIAL', 'TEXTURE', 'LIGHT'}:
                pending.append(user)
    return objects


def replace_problem(datablock, replacement):
    """Return why a data-block can't be replaced by another, or None."""
    if datablock.id_type != 'NODETREE':
        return None
    if replacement.bl_idname != datablock.bl_idname:
        return "The node groups are of different types"
    if replacement in all_users(datablock):
        return "The replacement contains this node group itself"
    return None


def _object_items(objects):
    return sorted(
        ((obj.name_full, OBJECT_ICONS.get(obj.type, 'QUESTION'))
         for obj in objects),
        key=lambda item: item[0].casefold())


def _other_items(users):
    return sorted(
        ("{}: {}".format(user.bl_rna.name, user.name_full), 'DOT')
        for user in users)


def _collection_sections(collection):
    objects = {'MESH': [], 'LIGHT': [], 'CAMERA': [], None: []}
    for obj in collection.all_objects:
        objects.get(obj.type, objects[None]).append(obj)

    users = [user for user in bpy.data.user_map(subset=[collection])
             .get(collection, ()) if user.id_type != 'SCENE']
    parents = [user for user in users if user.id_type == 'COLLECTION']

    sections = [
        ("Meshes", _object_items(objects['MESH'])),
        ("Lights", _object_items(objects['LIGHT'])),
        ("Cameras", _object_items(objects['CAMERA'])),
        ("Other", _object_items(objects[None])),
        ("Child Collections", [
            (name, 'OUTLINER_OB_GROUP_INSTANCE')
            for name in data.names(set(collection.children_recursive))]),
        ("Parent Collections", [
            (name, 'OUTLINER_OB_GROUP_INSTANCE')
            for name in data.names(parents)]),
    ]
    others = [user for user in users if user not in parents]
    if others:
        sections.append(("Used By", _other_items(others)))
    return sections


def sections(category, datablock):
    """Return [(title, [(text, icon), ...]), ...] for an inspect dialog.

    Without a data-block all sections are empty.
    """
    if category.key == "collections":
        if datablock:
            return _collection_sections(datablock)
        return [(title, []) for title in (
            "Meshes", "Lights", "Cameras", "Other",
            "Child Collections", "Parent Collections")]

    found = all_users(datablock) if datablock else {}
    result = []
    for title, kind, icon in _SECTIONS[category.key]:
        matches = [user for user, k in found.items() if k == kind]
        if kind == 'OBJECT':
            items = _object_items(matches)
        else:
            items = [(name, icon) for name in data.names(matches)]
        result.append((title, items))

    listed = {kind for _title, kind, _icon in _SECTIONS[category.key]}
    others = [user for user, kind in found.items() if kind not in listed]
    if others:
        result.append(("Other Users", _other_items(others)))
    return result
