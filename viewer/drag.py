# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Drag materials and meshes from the viewer to the 3D view.

The window in which a mouse button is pressed gets all mouse events until the
button is released, even if the mouse is somewhere else. So the operator runs
in the viewer and finds out by itself which 3D view is under the mouse.
"""

import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix
from mathutils import Vector

from . import canvas
from . import draw
from . import scene
from . import state

DRAGGABLE = {"materials", "meshes"}

# meshes with more edges are shown as a box while dragging
MAX_EDGES = 50000

_BOX_EDGES = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4),
              (0, 4), (1, 5), (2, 6), (3, 7))


def _box_lines(low, high):
    corners = [Vector((x, y, z)) for x, y, z in (
        (low.x, low.y, low.z), (high.x, low.y, low.z),
        (high.x, high.y, low.z), (low.x, high.y, low.z),
        (low.x, low.y, high.z), (high.x, low.y, high.z),
        (high.x, high.y, high.z), (low.x, high.y, high.z))]
    return [corners[index] for edge in _BOX_EDGES for index in edge]


def _mesh_lines(mesh):
    if not 0 < len(mesh.edges) <= MAX_EDGES:
        return _box_lines(*scene.bounds(mesh))
    positions = numpy.empty(len(mesh.vertices) * 3, numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    edges = numpy.empty(len(mesh.edges) * 2, numpy.int32)
    mesh.edges.foreach_get("vertices", edges)
    return positions.reshape(-1, 3)[edges]


class _Feedback:
    """What is drawn in the 3D view while something is dragged over it."""

    def __init__(self):
        self.region = 0       # pointer of the region under the mouse
        self.position = (0, 0)
        self.label = ""
        self.valid = False
        self.lines = None     # pairs of positions
        self.matrix = Matrix()
        self.batch = None
        self.shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        add = bpy.types.SpaceView3D.draw_handler_add
        self.handlers = [
            add(self.draw_lines, (), 'WINDOW', 'POST_VIEW'),
            add(self.draw_label, (), 'WINDOW', 'POST_PIXEL')]

    def remove(self):
        for handler in self.handlers:
            bpy.types.SpaceView3D.draw_handler_remove(handler, 'WINDOW')
        self.handlers.clear()

    def set_lines(self, lines, matrix):
        if lines is not self.lines:
            self.lines, self.batch = lines, None
        self.matrix = matrix

    def is_here(self):
        region = bpy.context.region
        return region is not None and region.as_pointer() == self.region

    def draw_lines(self):
        if self.lines is None or not self.is_here():
            return
        if self.batch is None:
            self.batch = batch_for_shader(
                self.shader, 'LINES', {"pos": self.lines})
        gpu.state.blend_set('ALPHA')
        with gpu.matrix.push_pop():
            gpu.matrix.multiply_matrix(self.matrix)
            # many lines on top of each other would hide the scene
            alpha = max(min(400 / len(self.lines), 1.0), 0.12)
            self.shader.uniform_float("color", canvas.ACCENT[:3] + (alpha,))
            self.batch.draw(self.shader)
        gpu.state.blend_set('NONE')

    def draw_label(self):
        if self.is_here():
            draw.begin()
            canvas.draw_tag(self.label, *self.position, self.valid)
            draw.end()
            gpu.state.blend_set('NONE')


class ATOMIC_OT_viewer_drag_item(bpy.types.Operator):
    """Drag a material or a mesh to the 3D view"""
    bl_idname = "atomic.viewer_drag_item"
    bl_label = "Drop from Data Viewer"
    bl_options = {'INTERNAL', 'UNDO'}

    uid: bpy.props.IntProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return state.is_viewer(context.area) \
            and state.category().key in DRAGGABLE

    def invoke(self, context, event):
        self.start = event.mouse_x, event.mouse_y
        self.feedback = None  # nothing is dragged before the mouse moves
        self.area = None      # the one that shows the feedback
        self.target = None    # (view, SurfaceHit or None)
        self.mesh_lines = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        item = state.find(self.uid)
        if item is None or not state.is_viewer(context.area):
            return self.finish(context, {'CANCELLED'})

        if event.type == 'MOUSEMOVE':
            if self.feedback is None and self.has_moved(context, event):
                self.feedback = _Feedback()
            if self.feedback:
                self.move(context, event, item)
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if self.feedback is None:
                # just a click: leaves no undo step behind
                return self.finish(context, {'CANCELLED'})
            self.move(context, event, item)
            return self.finish(context, self.drop(item))
        elif event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            return self.finish(context, {'CANCELLED'})
        return {'RUNNING_MODAL'}

    def cancel(self, context):
        self.finish(context, {'CANCELLED'})

    def finish(self, context, result):
        if self.feedback:
            self.feedback.remove()
            self.feedback = None
            if context.window:
                context.window.cursor_modal_restore()
        if self.area:
            self.area.tag_redraw()
        self.area = self.target = None
        state.snap.dragging = None
        state.tag_redraw()
        return result

    def has_moved(self, context, event):
        threshold = context.preferences.inputs.drag_threshold_mouse \
            * draw.ui_scale()
        return max(abs(event.mouse_x - self.start[0]),
                   abs(event.mouse_y - self.start[1])) > threshold

    def move(self, context, event, item):
        view = scene.view_at(context.window, event.mouse_x, event.mouse_y)
        area = view.area if view else None
        if self.area and self.area != area:
            self.area.tag_redraw()
        self.area = area

        # the tag next to the mouse, in the viewer or in the 3D view
        state.snap.dragging = None if view else (
            item.name, event.mouse_x - context.region.x,
            event.mouse_y - context.region.y)
        state.tag_redraw()
        context.window.cursor_modal_set('HAND')

        feedback = self.feedback
        self.target = None
        if view is None:
            feedback.region = 0
            return
        feedback.region = view.region.as_pointer()
        feedback.position = view.position
        if item.id_type == 'MATERIAL':
            self.move_material(view, item)
        else:
            self.move_mesh(view, item)
        area.tag_redraw()

    def move_material(self, view, item):
        feedback = self.feedback
        surface = scene.surface_at(view)
        self.target = view, surface
        if surface is None:
            feedback.valid = False
            feedback.label = "Drop {} on an object".format(item.name)
            feedback.set_lines(None, Matrix())
            return
        obj = surface.obj
        problem = scene.material_problem(obj, item)
        feedback.valid = problem is None
        feedback.label = problem or "{}  \u2192  {}".format(
            item.name, obj.name)
        if problem is None and len(obj.material_slots) > 1:
            feedback.label += "  (slot {})".format(surface.slot + 1)
        corners = [Vector(corner) for corner in obj.bound_box]
        feedback.set_lines(_box_lines(
            Vector(map(min, zip(*corners))), Vector(map(max, zip(*corners)))),
            obj.matrix_world.copy())

    def move_mesh(self, view, item):
        feedback = self.feedback
        self.target = view, None
        feedback.valid = not scene.is_editing(view.window)
        if not feedback.valid:
            feedback.label = "Switch to Object Mode to add objects"
            feedback.set_lines(None, Matrix())
            return
        if self.mesh_lines is None:
            self.mesh_lines = _mesh_lines(item)
        feedback.label = "Add " + item.name
        feedback.set_lines(self.mesh_lines, scene.standing_matrix(
            item, scene.place_at(view)))

    def drop(self, item):
        if self.target is None:
            return {'CANCELLED'}  # not over a 3D view
        if not self.feedback.valid:
            self.report({'WARNING'}, self.feedback.label)
            return {'CANCELLED'}

        view, surface = self.target
        if item.id_type == 'MATERIAL':
            scene.assign_material(surface.obj, item, surface.slot)
            message = "Assigned {} to {}".format(item.name, surface.obj.name)
        else:
            obj = scene.add_object(
                view.window, item, self.feedback.matrix.to_translation(),
                view.space)
            message = "Added {}".format(obj.name)
        state.invalidate()
        self.report({'INFO'}, message)
        return {'FINISHED'}


register, unregister = bpy.utils.register_classes_factory((
    ATOMIC_OT_viewer_drag_item,))
