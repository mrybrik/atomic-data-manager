# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Detection of data-blocks that still have a default name."""

import re

import bpy

OBJECT_NAMES = (
    # curves and surfaces
    "BezierCircle", "BezierCurve", "NurbsCircle", "NurbsCurve", "NurbsPath",
    "SurfCircle", "SurfCurve", "SurfCylinder", "SurfPatch", "SurfSphere",
    "SurfTorus", "Surface", "Curve", "Curves",
    # grease pencil
    "GPencil", "Stroke", "Suzanne", "LineArt",
    # lights and light probes
    "Area", "Light", "Point", "Spot", "Sun",
    "IrradianceVolume", "ReflectionCubemap", "ReflectionPlane",
    "Sphere", "Volume",
    # meshes
    "Circle", "Cone", "Cube", "Cylinder", "Grid", "Icosphere", "Plane",
    "Torus",
    # miscellaneous
    "Mball", "Text", "Armature", "Lattice", "Empty", "Camera", "Speaker",
    "Field", "PointCloud",
)

_NUMBERED = re.compile(r".*\.\d{3,}$")


def is_unnamed(datablock, default_names):
    # "Cube" and "Cube.001" are default names, "Cubemap" is not
    return datablock.name in default_names \
        or bool(_NUMBERED.match(datablock.name))


def _count(datablocks, default_names):
    return sum(is_unnamed(item, default_names) for item in datablocks)


def count(category):
    return _count(category.data, category.default_names)


def count_objects():
    return _count(bpy.data.objects, OBJECT_NAMES)
