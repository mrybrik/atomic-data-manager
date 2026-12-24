# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Drawing primitives of the viewer: shapes, icons, pictures and text."""

import os
import struct
import zlib

import blf
import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader

ICONS = (
    "collections", "images", "lights", "materials",
    "node_groups", "particles", "textures", "worlds",
    "search", "plus", "trash", "duplicate",
    "rename", "replace", "shield", "undo",
    "grid", "list", "refresh", "broom",
    "import", "warning", "link", "asset",
    "atom", "users", "close", "sort",
    "sidebar", "check", "empty", "more",
)
_ICON_COLUMNS, _ICON_ROWS = 8, 4

# How the shader fills a shape
RECT, SPHERE, SKY, PICTURE, MASK = range(5)

_FRAGMENT = """
void main()
{
  vec2 half_size = rect.zw * 0.5;
  vec2 p = (uv - 0.5) * rect.zw;
  float radius = min(params.x, min(half_size.x, half_size.y));
  vec2 q = abs(p) - half_size + radius;
  float dist = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
  float inside = clamp(0.5 - dist, 0.0, 1.0);
  int mode = int(params.z + 0.5);
  vec4 color = fill;

  if (mode == 1) {
    /* A lit sphere. */
    vec2 s = p / (min(half_size.x, half_size.y) * 0.74);
    float r = length(s);
    float z = sqrt(max(1.0 - r * r, 0.0));
    vec3 n = vec3(s, z);
    float diffuse = max(dot(n, normalize(vec3(-0.5, 0.65, 0.65))), 0.0);
    float shine = pow(
        max(dot(n, normalize(vec3(-0.32, 0.45, 0.9))), 0.0), 38.0);
    color.rgb = fill.rgb * (0.16 + 0.95 * diffuse) + shine * 0.45;
    float width = 1.0 / (min(half_size.x, half_size.y) * 0.74);
    color.a *= clamp((1.0 - r) / width + 0.5, 0.0, 1.0);
  }
  else if (mode == 2) {
    /* A gradient up to the horizon, and the ground. */
    float t = uv.y < 0.34 ? 0.0 : (uv.y - 0.34) / 0.66;
    color.rgb = uv.y < 0.34 ? fill.rgb * 0.35 :
                              mix(fill.rgb * 1.25 + 0.06, fill.rgb * 0.7, t);
  }
  else if (mode == 3) {
    /* A picture that covers the whole shape. */
    color = texture(image, (uv - 0.5) * source.zw + source.xy) * fill;
  }
  else if (mode == 4) {
    /* An icon of the atlas. */
    color.a *= texture(image, source.xy + uv * source.zw).r;
  }

  if (params.y > 0.0) {
    float edge = clamp(dist + params.y + 0.5, 0.0, 1.0);
    color = mix(color, source, edge * source.a);
    color.a = max(color.a, edge * source.a);
  }
  /* The framebuffer of a region converts linear colors to sRGB. */
  vec3 low = color.rgb / 12.92;
  vec3 high = pow((max(color.rgb, 0.0) + 0.055) / 1.055, vec3(2.4));
  color.rgb = mix(low, high, step(vec3(0.04045), color.rgb));
  frag_color = vec4(color.rgb, color.a * inside);
}
"""

_VERTEX = """
void main()
{
  uv = pos;
  gl_Position = mvp * vec4(rect.xy + pos * rect.zw, 0.0, 1.0);
}
"""


class _Resources:
    shader = None
    batch = None
    icons = None
    blank = None


_res = _Resources()


def _read_atlas():
    # The atlas is an unfiltered grayscale PNG, so it can be read without
    # adding an image data-block to the project.
    path = os.path.join(os.path.dirname(__file__), "icons.png")
    with open(path, "rb") as file:
        content = file.read()
    offset, chunks = 8, {}
    while offset < len(content):
        length, name = struct.unpack_from(">I4s", content, offset)
        chunks[name] = content[offset + 8:offset + 8 + length]
        offset += length + 12
    width, height = struct.unpack_from(">II", chunks[b"IHDR"])
    lines = numpy.frombuffer(zlib.decompress(chunks[b"IDAT"]), numpy.uint8)
    # the first byte of each line is the filter; textures are bottom-up
    return lines.reshape(height, width + 1)[::-1, 1:].astype("f4") / 255.0


def make_texture(pixels):
    """Make a texture from an array of height x width (x 4) floats."""
    height, width = pixels.shape[:2]
    pixels = numpy.ascontiguousarray(pixels, dtype=numpy.float32)
    buffer = gpu.types.Buffer('FLOAT', pixels.size, pixels.ravel())
    return gpu.types.GPUTexture(
        (width, height), format='R8' if pixels.ndim == 2 else 'RGBA8',
        data=buffer)


def _prepare():
    if _res.shader:
        return
    interface = gpu.types.GPUStageInterfaceInfo("atomic_viewer")
    interface.smooth('VEC2', "uv")
    info = gpu.types.GPUShaderCreateInfo()
    # 128 bytes, the most that is available everywhere
    info.push_constant('MAT4', "mvp")
    info.push_constant('VEC4', "rect")    # x, y, width, height
    info.push_constant('VEC4', "fill")
    info.push_constant('VEC4', "source")  # part of the image, or border color
    info.push_constant('VEC4', "params")  # radius, border width, mode
    info.sampler(0, 'FLOAT_2D', "image")
    info.vertex_in(0, 'VEC2', "pos")
    info.vertex_out(interface)
    info.fragment_out(0, 'VEC4', "frag_color")
    info.vertex_source(_VERTEX)
    info.fragment_source(_FRAGMENT)
    _res.shader = gpu.shader.create_from_info(info)
    _res.batch = batch_for_shader(
        _res.shader, 'TRI_STRIP', {"pos": ((0, 0), (1, 0), (0, 1), (1, 1))})
    _res.icons = make_texture(_read_atlas())
    _res.blank = make_texture(numpy.ones((1, 1, 4)))


def free():
    _res.shader = _res.batch = _res.icons = _res.blank = None


def begin():
    _prepare()
    gpu.state.blend_set('ALPHA')
    _res.shader.bind()
    _res.mvp = gpu.matrix.get_projection_matrix() \
        @ gpu.matrix.get_model_view_matrix()


def _draw(rect, fill, source, radius, border, mode, texture):
    shader = _res.shader
    shader.bind()
    gpu.state.blend_set('ALPHA')  # drawing text changes it
    shader.uniform_float("mvp", _res.mvp)
    shader.uniform_float("rect", rect)
    shader.uniform_float("fill", fill)
    shader.uniform_float("source", source)
    shader.uniform_float("params", (radius, border, mode, 0.0))
    shader.uniform_sampler("image", texture or _res.blank)
    _res.batch.draw(shader)


def shape(rect, fill, radius=0.0, border=None, border_width=0.0, mode=RECT):
    _draw(rect, fill, border or (0, 0, 0, 0), radius,
          border_width if border else 0.0, mode, None)


def picture(rect, texture, radius=0.0):
    """Draw a texture so that it covers the rectangle."""
    aspect = (texture.width / texture.height) / (rect[2] / rect[3])
    source = (0.5, 0.5, 1 / aspect, 1) if aspect > 1 else (0.5, 0.5, 1, aspect)
    _draw(rect, (1, 1, 1, 1), source, radius, 0.0, PICTURE, texture)


def icon(name, x, y, size, color):
    """Draw an icon centered at a position."""
    index = ICONS.index(name)
    width, height = 1 / _ICON_COLUMNS, 1 / _ICON_ROWS
    source = (index % _ICON_COLUMNS * width,
              1 - (index // _ICON_COLUMNS + 1) * height, width, height)
    _draw((round(x - size / 2), round(y - size / 2), size, size),
          color, source, 0.0, 0.0, MASK, _res.icons)


# -- text ------------------------------------------------------------------

_FONT = 0
_fitted = {}


def text_width(text, size):
    blf.size(_FONT, size)
    return blf.dimensions(_FONT, text)[0]


def fit(text, size, width):
    """Shorten a text in the middle so that it fits."""
    key = (text, round(size, 1), int(width))
    if key in _fitted:
        return _fitted[key]
    result = text
    if text_width(text, size) > width:
        low, high = 0, len(text)
        while low < high:
            middle = (low + high + 1) // 2
            head = (middle + 1) // 2
            tail = middle - head
            short = text[:head] + "\u2026" + (text[-tail:] if tail else "")
            if text_width(short, size) <= width:
                low = middle
            else:
                high = middle - 1
        head = (low + 1) // 2
        tail = low - head
        result = text[:head] + "\u2026" + (text[-tail:] if tail else "")
    if len(_fitted) > 5000:
        _fitted.clear()
    _fitted[key] = result
    return result


def text(string, x, y, size, color, align='LEFT'):
    """Draw a text that is vertically centered at a position."""
    blf.size(_FONT, size)
    if align != 'LEFT':
        width = blf.dimensions(_FONT, string)[0]
        x -= width if align == 'RIGHT' else width / 2
    blf.color(_FONT, *color)
    blf.position(_FONT, round(x), round(y - size * 0.36), 0)
    blf.draw(_FONT, string)


def scissor(region, rect):
    """Limit drawing to a part of the region, or to all of it."""
    # scissors are relative to the framebuffer of the region
    x, y, width, height = rect or (0, 0, region.width, region.height)
    gpu.state.scissor_set(
        int(x), int(y), max(int(width), 1), max(int(height), 1))


def ui_scale():
    return bpy.context.preferences.system.ui_scale
