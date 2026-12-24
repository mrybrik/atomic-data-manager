# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Use materials and meshes in the scene, and find out where in a 3D view."""

from typing import NamedTuple

import bmesh
import bpy
import numpy
from bpy_extras import view3d_utils
from mathutils import Matrix
from mathutils import Vector
from mathutils.geometry import intersect_line_plane

# how many hidden objects a ray may go through
_MAX_LAYERS = 64


class View(NamedTuple):
    """A 3D view, and a position in it in pixels."""
    window: object
    area: object
    region: object
    position: tuple

    @property
    def space(self):
        return self.area.spaces.active


class SurfaceHit(NamedTuple):
    obj: object
    location: Vector
    slot: int  # index of the material slot of the face, or -1


# -- finding the view ------------------------------------------------------

def _pixel_ratio(window):
    # window positions are in points on macOS, but the mouse is in pixels
    extent = max(area.x + area.width for area in window.screen.areas)
    return max(round(extent / max(window.width, 1)), 1)


def _view_in_window(window, x, y):
    for area in window.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        for region in area.regions:
            if region.type == 'WINDOW' \
                    and 0 <= x - region.x < region.width \
                    and 0 <= y - region.y < region.height:
                return View(window, area, region, (x - region.x, y - region.y))
    return None


def view_at(source, x, y):
    """Return the 3D view under the mouse, which may be in another window.

    The position is relative to the source window, as in its events.
    """
    ratio = _pixel_ratio(source)
    if 0 <= x < source.width * ratio and 0 <= y < source.height * ratio:
        return _view_in_window(source, x, y)

    screen_x, screen_y = source.x + x / ratio, source.y + y / ratio
    for window in bpy.context.window_manager.windows:
        if window != source:
            ratio = _pixel_ratio(window)
            view = _view_in_window(
                window, (screen_x - window.x) * ratio,
                (screen_y - window.y) * ratio)
            if view:
                return view
    return None


# -- finding the place in the view -----------------------------------------

def _ray(view):
    region, rv3d = view.region, view.region.data
    return (view3d_utils.region_2d_to_origin_3d(region, rv3d, view.position),
            view3d_utils.region_2d_to_vector_3d(region, rv3d, view.position))


def _slot_of_face(obj, depsgraph, index):
    """Return the material slot that a face of the evaluated mesh uses."""
    count = len(obj.material_slots)
    if not count:
        return -1
    mesh = obj.evaluated_get(depsgraph).data
    if obj.type == 'MESH' and 0 <= index < len(mesh.polygons):
        return min(mesh.polygons[index].material_index, count - 1)
    return min(obj.active_material_index, count - 1)


def surface_at(view):
    """Return what is visible under the mouse as a SurfaceHit, or None."""
    with bpy.context.temp_override(window=view.window, area=view.area):
        depsgraph = bpy.context.evaluated_depsgraph_get()
    scene, layer = view.window.scene, view.window.view_layer
    origin, direction = _ray(view)

    for _layer in range(_MAX_LAYERS):
        hit, location, _normal, index, obj, _matrix = scene.ray_cast(
            depsgraph, origin, direction)
        if not hit:
            return None
        obj = obj.original
        # Local view and hidden object types aren't known to the ray. Objects
        # of instanced collections aren't in the view layer, but visible.
        if obj.name not in layer.objects \
                or obj.visible_get(view_layer=layer, viewport=view.space):
            return SurfaceHit(
                obj, location, _slot_of_face(obj, depsgraph, index))
        step = max((location - origin).length * 1e-5, 1e-4)
        origin = location + direction * step
    return None


def place_at(view):
    """Return where to put a new object: on a surface or on the floor."""
    surface = surface_at(view)
    if surface:
        return surface.location

    rv3d = view.region.data
    origin, direction = _ray(view)
    floor = intersect_line_plane(
        origin, origin + direction, Vector(), Vector((0, 0, 1)))
    # not behind the viewer, nor close to the horizon
    if floor and (floor - origin).dot(direction) > 0 and \
            (floor - rv3d.view_location).length < 20 * rv3d.view_distance:
        return floor
    return view3d_utils.region_2d_to_location_3d(
        view.region, rv3d, view.position, rv3d.view_location)


# -- changing the scene ----------------------------------------------------

def material_problem(obj, material):
    """Return why an object can't use a material, or None."""
    if not hasattr(obj.data, "materials"):
        return "{} can't have materials".format(obj.name)
    if bool(material.is_grease_pencil) != (obj.type == 'GREASEPENCIL'):
        return "{} needs another type of material".format(obj.name)
    if not obj.is_editable or not (
            obj.material_slots or obj.data.is_editable):
        return "{} is linked and can't be changed".format(obj.name)
    return None


def assign_material(obj, material, slot=-1):
    """Assign a material to a slot, or to the active one."""
    if not obj.material_slots:
        obj.data.materials.append(material)
        return
    if not 0 <= slot < len(obj.material_slots):
        slot = obj.active_material_index
    obj.material_slots[slot].material = material


def bounds(mesh):
    """Return the lowest and highest corner of a mesh."""
    if not mesh.vertices:
        return Vector(), Vector()
    positions = numpy.empty(len(mesh.vertices) * 3, numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    positions = positions.reshape(-1, 3)
    return Vector(positions.min(axis=0)), Vector(positions.max(axis=0))


def standing_matrix(mesh, location):
    """Return the matrix that puts the bottom of a mesh on a location."""
    low, high = bounds(mesh)
    middle = (low + high) / 2
    return Matrix.Translation(
        location - Vector((middle.x, middle.y, low.z)))


def add_object(window, mesh, location, space=None):
    """Add an object with a mesh to the scene of a window and select it."""
    layer = window.view_layer
    obj = bpy.data.objects.new(mesh.name, mesh)
    obj.location = location

    target = layer.active_layer_collection
    if target.is_visible and target.collection.is_editable:
        target.collection.objects.link(obj)
    else:
        window.scene.collection.objects.link(obj)
    if space and space.local_view:
        obj.local_view_set(space, True)

    for other in list(layer.objects.selected):
        other.select_set(False, view_layer=layer)
    obj.select_set(True, view_layer=layer)
    layer.objects.active = obj
    return obj


def is_editing(window):
    """True if an object can't be added because of the mode."""
    obj = window.view_layer.objects.active
    return obj is not None and obj.mode != 'OBJECT'


# -- new meshes ------------------------------------------------------------

SHAPES = {
    'CUBE': ("Cube", 'MESH_CUBE',
             lambda bm: bmesh.ops.create_cube(bm, size=2, calc_uvs=True)),
    'PLANE': ("Plane", 'MESH_PLANE',
              lambda bm: bmesh.ops.create_grid(
                  bm, x_segments=1, y_segments=1, size=1, calc_uvs=True)),
    'SPHERE': ("Sphere", 'MESH_UVSPHERE',
               lambda bm: bmesh.ops.create_uvsphere(
                   bm, u_segments=32, v_segments=16, radius=1,
                   calc_uvs=True)),
    'ICOSPHERE': ("Icosphere", 'MESH_ICOSPHERE',
                  lambda bm: bmesh.ops.create_icosphere(
                      bm, subdivisions=2, radius=1, calc_uvs=True)),
    'CYLINDER': ("Cylinder", 'MESH_CYLINDER',
                 lambda bm: bmesh.ops.create_cone(
                     bm, cap_ends=True, segments=32, radius1=1, radius2=1,
                     depth=2, calc_uvs=True)),
    'CONE': ("Cone", 'MESH_CONE',
             lambda bm: bmesh.ops.create_cone(
                 bm, cap_ends=True, segments=32, radius1=1, radius2=0,
                 depth=2, calc_uvs=True)),
    'SUZANNE': ("Suzanne", 'MESH_MONKEY',
                lambda bm: bmesh.ops.create_monkey(bm, calc_uvs=True)),
    'EMPTY': ("Empty", 'MESH_DATA', None),
}


def new_mesh(name, shape):
    mesh = bpy.data.meshes.new(name)
    create = SHAPES[shape][2]
    if create:
        bm = bmesh.new()
        try:
            bm.loops.layers.uv.new("UVMap")
            create(bm)
            bm.to_mesh(mesh)
        finally:
            bm.free()
    return mesh
