# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Drawing primitives of the viewer: shapes, icons, pictures and text."""

import os
import struct
import zlib
from functools import lru_cache

import blf
import bpy
import gpu
import numpy
from mathutils import Matrix

ICONS = (
    "collections", "images", "lights", "materials",
    "node_groups", "particles", "textures", "worlds",
    "search", "plus", "trash", "duplicate",
    "rename", "replace", "shield", "undo",
    "grid", "list", "refresh", "broom",
    "import", "warning", "link", "asset",
    "atom", "users", "close", "sort",
    "sidebar", "check", "empty", "meshes",
)
_ICON_COLUMNS, _ICON_ROWS = 8, 4

# How the shader fills a shape
RECT, SPHERE, SKY, PICTURE, ICON, TEXT = range(6)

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
    color.a *= texture(icons, source.xy + uv * source.zw).r;
  }
  else if (mode == 5) {
    color.a *= texture(glyphs, source.xy + uv * source.zw).r;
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
  uv = corner;
  rect = in_rect;
  fill = in_fill;
  source = in_source;
  params = in_params;
  gl_Position = mvp * vec4(in_rect.xy + corner * in_rect.zw, 0.0, 1.0);
}
"""

# two triangles
_CORNERS = numpy.array(
    ((0, 0), (1, 0), (0, 1), (0, 1), (1, 0), (1, 1)), numpy.float32)


class _Resources:
    shader = None
    format = None
    icons = None
    blank = None
    glyphs = None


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
    info.push_constant('MAT4', "mvp")
    info.sampler(0, 'FLOAT_2D', "image")
    info.sampler(1, 'FLOAT_2D', "icons")
    info.sampler(2, 'FLOAT_2D', "glyphs")
    info.vertex_in(0, 'VEC2', "corner")
    _res.format = gpu.types.GPUVertFormat()
    _res.format.attr_add(
        id="corner", comp_type='F32', len=2, fetch_mode='FLOAT')
    for index, name in enumerate(_ATTRIBUTES):
        interface.flat('VEC4', name)
        info.vertex_in(index + 1, 'VEC4', "in_" + name)
        _res.format.attr_add(
            id="in_" + name, comp_type='F32', len=4, fetch_mode='FLOAT')
    info.vertex_out(interface)
    info.fragment_out(0, 'VEC4', "frag_color")
    info.vertex_source(_VERTEX)
    info.fragment_source(_FRAGMENT)
    _res.shader = gpu.shader.create_from_info(info)
    _res.icons = make_texture(_read_atlas())
    _res.blank = make_texture(numpy.ones((1, 1, 4)))
    _res.glyphs = _Glyphs()


def free():
    _res.__dict__.clear()


# -- recording -------------------------------------------------------------

# rect:   x, y, width, height
# fill:   color
# source: part of the texture, or color of the border
# params: radius, border width, mode
_ATTRIBUTES = ("rect", "fill", "source", "params")

_shapes = []   # 16 numbers for each shape, in the order of drawing
_batches = []  # [index of the first shape, picture, scissor rectangle]


def begin():
    """Start to record a frame. Nothing is drawn until end()."""
    _prepare()
    _shapes.clear()
    _batches.clear()
    _batches.append((0, None, None))
    _res.glyphs.begin()


def end():
    """Draw everything that was recorded, with as few draw calls as possible.

    Each call has a high cost, no matter how small the shape is. So there is
    only one, plus one for each picture.
    """
    viewport = gpu.state.viewport_get()
    if _res.glyphs.update():
        # drawing to a texture changes the state of the GPU
        gpu.state.viewport_set(*viewport)

    count = len(_shapes) // 16
    shapes = numpy.array(_shapes, numpy.float32).reshape(count, 4, 4)
    vertices = gpu.types.GPUVertBuf(_res.format, count * 6)
    vertices.attr_fill("corner", numpy.tile(_CORNERS, (count, 1)))
    for index, name in enumerate(_ATTRIBUTES):
        vertices.attr_fill(
            "in_" + name, numpy.repeat(shapes[:, index], 6, axis=0))
    batch = gpu.types.GPUBatch(type='TRIS', buf=vertices)

    shader = _res.shader
    shader.bind()
    gpu.state.blend_set('ALPHA')
    shader.uniform_float("mvp", gpu.matrix.get_projection_matrix()
                         @ gpu.matrix.get_model_view_matrix())
    shader.uniform_sampler("icons", _res.icons)
    shader.uniform_sampler("glyphs", _res.glyphs.texture)

    limits = [start for start, _picture, _clip in _batches[1:]] + [count]
    for (start, texture, clip), stop in zip(_batches, limits):
        if start == stop:
            continue
        gpu.state.scissor_set(*(clip or (0, 0, viewport[2], viewport[3])))
        shader.uniform_sampler("image", texture or _res.blank)
        batch.draw_range(
            shader, elem_start=start * 6, elem_count=(stop - start) * 6)
    gpu.state.scissor_set(0, 0, viewport[2], viewport[3])


def clip(rect=None):
    """Limit what follows to a part of the region, or to all of it."""
    if rect:
        x, y, width, height = rect
        rect = (int(x), int(y), max(int(width), 1), max(int(height), 1))
    _batches.append((len(_shapes) // 16, None, rect))


def shape(rect, fill, radius=0.0, border=None, border_width=0.0, mode=RECT):
    _shapes.extend((
        *rect, *fill, *(border or (0, 0, 0, 0)),
        radius, border_width if border else 0.0, mode, 0.0))


def picture(rect, texture, radius=0.0):
    """Draw a texture so that it covers the rectangle."""
    aspect = (texture.width / texture.height) / (rect[2] / rect[3])
    source = (0.5, 0.5, 1 / aspect, 1) if aspect > 1 else (0.5, 0.5, 1, aspect)
    current = _batches[-1][2]
    start = len(_shapes) // 16
    _batches.append((start, texture, current))
    _shapes.extend(
        (*rect, 1.0, 1.0, 1.0, 1.0, *source, radius, 0.0, PICTURE, 0.0))
    _batches.append((start + 1, None, current))


def _icon_source(name):
    index = ICONS.index(name)
    width, height = 1 / _ICON_COLUMNS, 1 / _ICON_ROWS
    return (index % _ICON_COLUMNS * width,
            1 - (index // _ICON_COLUMNS + 1) * height, width, height)


_ICON_SOURCES = {name: _icon_source(name) for name in ICONS}


def icon(name, x, y, size, color):
    """Draw an icon centered at a position."""
    _shapes.extend((
        round(x - size / 2), round(y - size / 2), size, size,
        *color, *_ICON_SOURCES[name], 0.0, 0.0, ICON, 0.0))


# -- text ------------------------------------------------------------------

_FONT = 0


class _Glyphs:
    """A texture with all texts that were drawn recently.

    Drawing a text with blf takes a draw call and is by far the slowest part
    of a frame, so each text is drawn only once.
    """

    WIDTH, HEIGHT = 4096, 2048

    def __init__(self):
        self.texture = gpu.types.GPUTexture(
            (self.WIDTH, self.HEIGHT), format='R8')
        self.buffer = gpu.types.GPUFrameBuffer(color_slots=self.texture)
        self.clear()

    def clear(self):
        self.slots = {}    # {(text, size): (x, y, width, height)}
        self.pending = []  # texts that aren't in the texture yet
        self.x = self.y = self.line = 0
        self.is_full = False
        self.is_empty = True
        self.is_new = True

    def begin(self):
        if self.is_full:
            self.clear()
        else:
            self.is_new = False

    def slot(self, string, size):
        key = (string, size)
        slot = self.slots.get(key)
        if slot is None:
            width = min(int(text_width(string, size)) + 4, self.WIDTH)
            height = int(size * 1.6) + 2
            if self.x + width > self.WIDTH:
                self.x, self.y, self.line = 0, self.y + self.line, 0
            if self.y + height > self.HEIGHT:
                # start over in the next frame, with only what is shown then
                self.is_full = True
                return None
            slot = self.slots[key] = (self.x, self.y, width, height)
            self.pending.append((string, size, self.x, self.y))
            self.x += width
            self.line = max(self.line, height)
        return slot

    def update(self):
        """Draw the new texts. Return whether there were any."""
        if not self.pending and not self.is_empty:
            return False
        with self.buffer.bind():
            with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
                gpu.state.viewport_set(0, 0, self.WIDTH, self.HEIGHT)
                gpu.state.scissor_set(0, 0, self.WIDTH, self.HEIGHT)
                gpu.matrix.load_identity()
                gpu.matrix.load_projection_matrix(pixel_matrix(
                    self.WIDTH, self.HEIGHT))
                if self.is_empty:
                    self.buffer.clear(color=(0.0, 0.0, 0.0, 0.0))
                    self.is_empty = False
                gpu.state.blend_set('ALPHA')
                blf.color(_FONT, 1.0, 1.0, 1.0, 1.0)
                for string, size, x, y in self.pending:
                    blf.size(_FONT, size)
                    blf.position(_FONT, x + 2, y + _baseline(size), 0)
                    blf.draw(_FONT, string)
        self.pending.clear()
        return True


def pixel_matrix(width, height):
    """A projection matrix for coordinates in pixels."""
    return Matrix(((2 / width, 0, 0, -1), (0, 2 / height, 0, -1),
                   (0, 0, 1, 0), (0, 0, 0, 1)))


def _baseline(size):
    return int(size * 0.45) + 1


@lru_cache(maxsize=8192)
def text_width(string, size):
    blf.size(_FONT, size)
    return blf.dimensions(_FONT, string)[0]


@lru_cache(maxsize=4096)
def fit(string, size, width):
    """Shorten a text in the middle so that it fits."""
    if text_width(string, size) <= width:
        return string
    low, high = 0, len(string)
    while low < high:
        middle = (low + high + 1) // 2
        if text_width(_shorten(string, middle), size) <= width:
            low = middle
        else:
            high = middle - 1
    return _shorten(string, low)


def _shorten(string, length):
    head = (length + 1) // 2
    tail = length - head
    return string[:head] + "\u2026" + (string[-tail:] if tail else "")


def text(string, x, y, size, color, align='LEFT'):
    """Draw a text that is vertically centered at a position."""
    if not string:
        return
    slot = _res.glyphs.slot(string, size)
    if slot is None:
        return
    if align != 'LEFT':
        width = text_width(string, size)
        x -= width if align == 'RIGHT' else width / 2
    left, bottom, width, height = slot
    across, up = 1 / _Glyphs.WIDTH, 1 / _Glyphs.HEIGHT
    _shapes.extend((
        round(x) - 2, round(y - size * 0.36) - _baseline(size),
        width, height, *color,
        left * across, bottom * up, width * across, height * up,
        0.0, 0.0, TEXT, 0.0))


def is_incomplete():
    """True if a text was left out, so another redraw is needed."""
    # not if there are too many texts for one frame, as it wouldn't help
    return _res.glyphs.is_full and not _res.glyphs.is_new


def ui_scale():
    return bpy.context.preferences.system.ui_scale
