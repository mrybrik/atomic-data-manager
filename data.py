# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""The data-block categories Atomic manages, and helpers to access them."""

from typing import NamedTuple

import bpy


class Category(NamedTuple):
    key: str        # attribute of bpy.data, and name of the panel toggle
    singular: str
    label: str
    icon: str       # icon of the category buttons
    list_icon: str  # icon of the items in dialogs
    default_names: tuple  # names Blender gives to new data-blocks

    @property
    def enum(self):
        return self.key.upper()

    @property
    def field(self):
        return self.key + "_field"

    @property
    def data(self):
        return getattr(bpy.data, self.key)


CATEGORIES = (
    Category("collections", "collection", "Collections", 'GROUP',
             'OUTLINER_OB_GROUP_INSTANCE', ("Collection",)),
    Category("images", "image", "Images", 'IMAGE_DATA',
             'IMAGE_DATA', ("Untitled",)),
    Category("lights", "light", "Lights", 'LIGHT',
             'OUTLINER_OB_LIGHT', ("Light", "Area", "Point", "Spot", "Sun")),
    Category("materials", "material", "Materials", 'MATERIAL',
             'MATERIAL', ("Material",)),
    Category("node_groups", "node group", "Node Groups", 'NODETREE',
             'NODETREE', ("NodeGroup", "Geometry Nodes", "Compositor Nodes",
                          "Compositing Nodetree")),
    Category("particles", "particle system", "Particles", 'PARTICLES',
             'PARTICLES', ("ParticleSettings", "ParticleSystem")),
    Category("textures", "texture", "Textures", 'TEXTURE',
             'TEXTURE', ("Texture",)),
    Category("worlds", "world", "Worlds", 'WORLD',
             'WORLD', ("World",)),
)

# Only the viewer manages these: nuking them would remove all mesh objects.
MESHES = Category("meshes", "mesh", "Meshes", 'MESH_DATA', 'MESH_DATA',
                  ("Mesh", "Circle", "Cone", "Cube", "Cylinder", "Grid",
                   "Icosphere", "Plane", "Sphere", "Suzanne", "Torus"))
VIEWER_CATEGORIES = tuple(sorted(
    CATEGORIES + (MESHES,), key=lambda category: category.label))

BY_KEY = {category.key: category for category in VIEWER_CATEGORIES}
BY_ENUM = {category.enum: category for category in CATEGORIES}

# (identifier, label, icon) of the modes of the statistics panel
STATS_MODES = (
    ('OVERVIEW', "Overview", 'FILE'),
    ('COLLECTIONS', "Collections", 'GROUP'),
    ('IMAGES', "Images", 'IMAGE_DATA'),
    ('LIGHTS', "Lights", 'LIGHT'),
    ('MATERIALS', "Materials", 'MATERIAL'),
    ('OBJECTS', "Objects", 'OBJECT_DATA'),
    ('NODE_GROUPS', "Node Groups", 'NODETREE'),
    ('PARTICLES', "Particle Systems", 'PARTICLES'),
    ('TEXTURES', "Textures", 'TEXTURE'),
    ('WORLDS', "Worlds", 'WORLD'),
)

# images that Blender or other add-ons create and expect to find
_RESERVED_IMAGE_TYPES = {'RENDER_RESULT', 'COMPOSITING'}
_RESERVED_IMAGE_NAMES = {"Render Result", "Viewer Node", "D-NOISE Export"}


def is_reserved(datablock):
    """True for images that must be neither listed nor removed."""
    return datablock.id_type == 'IMAGE' and (
        datablock.type in _RESERVED_IMAGE_TYPES
        or datablock.name in _RESERVED_IMAGE_NAMES)


def removable(category):
    """Every data-block of the category that may be removed."""
    return [item for item in category.data if not is_reserved(item)]


def find(category, name):
    """Return the data-block with that name or None.

    A linked and a local data-block can share a name: prefer the local one.
    """
    if not name:
        return None
    return category.data.get((name, None)) or category.data.get(name)


def names(datablocks):
    """Sorted display names, including the library of linked data."""
    return sorted((item.name_full for item in datablocks), key=str.casefold)


def remove(datablocks):
    """Remove data-blocks from the project and return how many."""
    datablocks = list(datablocks)
    if datablocks:
        bpy.data.batch_remove(datablocks)
    return len(datablocks)


def selected(atom):
    """Categories that are toggled on in the main panel."""
    return [c for c in CATEGORIES if getattr(atom, c.key)]
