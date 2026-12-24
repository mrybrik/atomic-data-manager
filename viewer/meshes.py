# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Thumbnails of meshes, for which Blender has no previews."""

import gpu
import numpy
from gpu_extras.batch import batch_for_shader

# larger meshes would take too long and are shown as an icon
MAX_TRIANGLES = 500000

WIDTH, HEIGHT = 256, 192  # the proportions of the cards
_FILL = 0.86  # part of the picture that the mesh fills

_COLOR = (0.66, 0.74, 0.78)
# axes of a view from the front right, slightly from above
_RIGHT = numpy.array((0.7986, 0.6018, 0.0), numpy.float32)
_UP = numpy.array((-0.2058, 0.2731, 0.9397), numpy.float32)
_BACK = numpy.array((0.5655, -0.7504, 0.3420), numpy.float32)
_LIGHT = numpy.array((-0.35, 0.65, 0.67), numpy.float32)

_shader = None


def free():
    global _shader
    _shader = None


def _get_shader():
    global _shader
    if _shader is None:
        interface = gpu.types.GPUStageInterfaceInfo("atomic_mesh")
        interface.flat('FLOAT', "light")
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('VEC4', "color")
        info.vertex_in(0, 'VEC4', "pos")  # the last number is the light
        info.vertex_out(interface)
        info.fragment_out(0, 'VEC4', "frag_color")
        info.vertex_source(
            "void main() { light = pos.w; "
            "gl_Position = vec4(pos.xyz, 1.0); }")
        info.fragment_source(
            "void main() { frag_color = vec4(color.rgb * light, 1.0); }")
        _shader = gpu.shader.create_from_info(info)
    return _shader


def _triangles(mesh):
    """Return triangles x 3 corners x (position, light) or None."""
    # known without making the triangles
    count = len(mesh.loops) - 2 * len(mesh.polygons)
    if not 0 < count <= MAX_TRIANGLES:
        return None
    positions = numpy.empty(len(mesh.vertices) * 3, numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    corners = numpy.empty(len(mesh.loop_triangles) * 3, numpy.int32)
    mesh.loop_triangles.foreach_get("vertices", corners)

    # into the space of the view, and the middle of the picture
    positions = positions.reshape(-1, 3) @ numpy.stack(
        (_RIGHT, _UP, _BACK), axis=1)
    low, high = positions.min(axis=0), positions.max(axis=0)
    size = max((high[0] - low[0]) * HEIGHT / WIDTH, high[1] - low[1])
    if not size > 0 or not numpy.isfinite(size):
        return None
    corners = (positions - (low + high) / 2)[corners].reshape(-1, 3, 3)

    normals = numpy.cross(
        corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals /= numpy.maximum(
        numpy.linalg.norm(normals, axis=1, keepdims=True), 1e-20)
    # both sides are lit
    normals *= numpy.where(normals[:, 2:] < 0, -1, 1)
    light = 0.28 + 0.8 * numpy.maximum(normals @ _LIGHT, 0)

    result = numpy.empty((len(corners), 3, 4), numpy.float32)
    scale = 2 * _FILL / size
    result[:, :, 0] = corners[:, :, 0] * scale * HEIGHT / WIDTH
    result[:, :, 1] = corners[:, :, 1] * scale
    # from -0.5 to 0.5, so nothing is clipped
    result[:, :, 2] = -corners[:, :, 2] / max(high[2] - low[2], 1e-9)
    result[:, :, 3] = light[:, None]
    return result


def render(mesh):
    """Return a texture with a picture of a mesh, or None."""
    triangles = _triangles(mesh)
    if triangles is None:
        return None
    shader = _get_shader()
    texture = gpu.types.GPUTexture((WIDTH, HEIGHT), format='RGBA8')
    depth = gpu.types.GPUTexture(
        (WIDTH, HEIGHT), format='DEPTH_COMPONENT32F')
    buffer = gpu.types.GPUFrameBuffer(depth_slot=depth, color_slots=texture)
    with buffer.bind():
        gpu.state.viewport_set(0, 0, WIDTH, HEIGHT)
        gpu.state.scissor_set(0, 0, WIDTH, HEIGHT)
        buffer.clear(color=(0.0, 0.0, 0.0, 0.0), depth=1.0)
        gpu.state.blend_set('NONE')
        gpu.state.depth_test_set('LESS_EQUAL')
        gpu.state.depth_mask_set(True)
        shader.uniform_float("color", (*_COLOR, 1.0))
        batch_for_shader(
            shader, 'TRIS', {"pos": triangles.reshape(-1, 4)}).draw(shader)
        gpu.state.depth_mask_set(False)
        gpu.state.depth_test_set('NONE')
    return texture
