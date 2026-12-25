# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""The sidebar of the viewer: properties of the active data-block."""

import bpy

from .. import config
from ..stats import users
from . import state

CATEGORY = "Atomic"  # name of the tab


class ViewerPanel:
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = CATEGORY

    @classmethod
    def poll(cls, context):
        return state.is_viewer(context.area) and state.active() is not None


class ATOMIC_PT_viewer_item(ViewerPanel, bpy.types.Panel):
    bl_idname = "ATOMIC_PT_viewer_item"
    bl_label = "Data-Block"

    @classmethod
    def poll(cls, context):
        return state.is_viewer(context.area)

    def draw(self, context):
        layout = self.layout
        item = state.active()
        if item is None:
            col = layout.column()
            col.active = False
            col.label(text="Select a data-block", icon='INFO')
            return

        if item.id_type in {'MATERIAL', 'WORLD', 'LIGHT', 'TEXTURE'}:
            if config.render_thumbnails():
                layout.template_preview(item, show_buttons=False)

        row = layout.row(align=True)
        row.enabled = item.is_editable
        row.prop(item, "name", text="")
        if item.id_type != 'COLLECTION':
            row.prop(item, "use_fake_user", text="")
        if item.library:
            layout.label(text=item.library.filepath, icon='LINKED')

        row = layout.row(align=True)
        row.operator("atomic.viewer_duplicate", text="", icon='DUPLICATE')
        row.operator("atomic.viewer_replace", text="", icon='UV_SYNC_SELECT')
        row.operator("atomic.viewer_select_users", text="",
                     icon='RESTRICT_SELECT_OFF')
        if ATOMIC_USE.poll():
            row.operator(
                "atomic.viewer_use", icon='CHECKMARK',
                text="Set as World" if item.id_type == 'WORLD' else "Assign")
        row.operator("atomic.viewer_delete", text="", icon='TRASH')


ATOMIC_USE = bpy.ops.atomic.viewer_use


def _first_node(item, node_type):
    nodes = item.node_tree.nodes if item.node_tree else ()
    return next((node for node in nodes if node.type == node_type), None)


class ATOMIC_PT_viewer_properties(ViewerPanel, bpy.types.Panel):
    bl_idname = "ATOMIC_PT_viewer_properties"
    bl_label = "Properties"

    def draw(self, context):
        item = state.active()
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.enabled = item.is_editable
        getattr(self, "draw_" + item.id_type.lower())(layout, item)

    @staticmethod
    def props(layout, item, *names):
        col = layout.column()
        for name in names:
            if hasattr(item, name):
                col.prop(item, name)

    def draw_collection(self, layout, item):
        self.props(layout, item, "color_tag", "hide_select", "hide_viewport",
                   "hide_render", "instance_offset")

    def draw_image(self, layout, item):
        if item.has_data:
            layout.label(text="{} \u00d7 {} px, {} bit".format(
                item.size[0], item.size[1], item.depth))
        self.props(layout, item, "source")
        if item.source == 'GENERATED':
            self.props(layout, item, "generated_width", "generated_height",
                       "generated_type", "generated_color")
        else:
            layout.prop(item, "filepath", text="File")
        layout.prop(item.colorspace_settings, "name", text="Color Space")
        self.props(layout, item, "alpha_mode")

        row = layout.row(align=True)
        operator = "atomic.viewer_image_file"
        if item.packed_files:
            row.operator(operator, text="Unpack").action = 'UNPACK'
        else:
            sub = row.row(align=True)
            # Blender doesn't pack generated images without own pixels
            sub.enabled = item.source != 'GENERATED' or item.is_dirty
            sub.operator(operator, text="Pack").action = 'PACK'
        sub = row.row(align=True)
        sub.enabled = item.source != 'GENERATED'
        sub.operator(operator, text="Reload").action = 'RELOAD'

    def draw_light(self, layout, item):
        self.props(layout, item, "type", "color", "energy", "exposure")
        if item.type in {'POINT', 'SPOT'}:
            self.props(layout, item, "shadow_soft_size")
        if item.type == 'SPOT':
            self.props(layout, item, "spot_size", "spot_blend")
        elif item.type == 'SUN':
            self.props(layout, item, "angle")
        elif item.type == 'AREA':
            self.props(layout, item, "shape", "size")
            if item.shape in {'RECTANGLE', 'ELLIPSE'}:
                self.props(layout, item, "size_y")
        layout.prop(item, "use_shadow", text="Cast Shadow")

    def draw_material(self, layout, item):
        node = _first_node(item, 'BSDF_PRINCIPLED')
        if node:
            col = layout.column()
            for name in ("Base Color", "Metallic", "Roughness", "IOR",
                         "Alpha", "Emission Color", "Emission Strength"):
                socket = node.inputs.get(name)
                if socket is None:
                    continue
                if socket.is_linked:
                    row = col.row()
                    row.active = False
                    row.label(text=name + ": linked", icon='NODETREE')
                else:
                    col.prop(socket, "default_value", text=name)
        col = layout.column(heading="Viewport")
        col.prop(item, "diffuse_color", text="Color")
        self.props(layout, item, "surface_render_method",
                   "use_backface_culling", "pass_index")

    def draw_mesh(self, layout, item):
        col = layout.column(align=True)
        for name in ("Vertices", "Edges", "Polygons"):
            col.label(text="{}: {:,}".format(
                name, len(getattr(item, name.lower()))))
        for name, values in (
                ("UV Maps", item.uv_layers),
                ("Color Attributes", item.color_attributes),
                ("Shape Keys", item.shape_keys.key_blocks
                 if item.shape_keys else ())):
            if len(values):
                col.label(text="{}: {}".format(name, len(values)))
        if item.materials:
            col = layout.column(align=True)
            col.label(text="Materials")
            for material in item.materials:
                col.label(
                    text=material.name_full if material else "Empty Slot",
                    icon='MATERIAL', translate=False)

    def draw_nodetree(self, layout, item):
        layout.label(text="{} nodes, {} links".format(
            len(item.nodes), len(item.links)))
        self.props(layout, item, "description", "color_tag")
        if item.type == 'GEOMETRY':
            self.props(layout, item, "is_modifier", "is_tool")
        sockets = [i for i in item.interface.items_tree
                   if i.item_type == 'SOCKET']
        if sockets:
            col = layout.column(align=True)
            col.label(text="Interface")
            for socket in sockets:
                row = col.row(align=True)
                row.label(
                    text="", icon='IMPORT' if socket.in_out == 'INPUT'
                    else 'EXPORT')
                row.prop(socket, "name", text="")

    def draw_particle(self, layout, item):
        layout.row().prop(item, "type", expand=True)
        self.props(layout, item, "count")
        if item.type == 'EMITTER':
            self.props(layout, item, "frame_start", "frame_end", "lifetime")
        else:
            self.props(layout, item, "hair_length", "hair_step")
        self.props(layout, item, "render_type", "particle_size")

    def draw_texture(self, layout, item):
        self.props(layout, item, "type")
        if item.type == 'IMAGE':
            layout.template_ID(item, "image", open="image.open")
        self.props(layout, item, "noise_scale", "noise_depth", "intensity",
                   "contrast", "saturation")

    def draw_world(self, layout, item):
        node = _first_node(item, 'BACKGROUND')
        if node:
            for name in ("Color", "Strength"):
                socket = node.inputs[name]
                if not socket.is_linked:
                    layout.prop(socket, "default_value", text=name)
        layout.prop(item, "color", text="Viewport")


class ATOMIC_PT_viewer_users(ViewerPanel, bpy.types.Panel):
    bl_idname = "ATOMIC_PT_viewer_users"
    bl_label = "Used By"

    def draw(self, context):
        layout = self.layout
        item = state.active()
        # finding the users is too slow to be done on every redraw
        uid = item.session_uid
        if uid not in state.snap.sections:
            state.snap.sections[uid] = [
                section for section in users.sections(state.category(), item)
                if section[1]]
        sections = state.snap.sections[uid]

        if not sections:
            layout.label(text="Empty" if item.id_type == 'COLLECTION'
                         else "Nothing uses this", icon='INFO')
        for title, entries in sections:
            col = layout.column(align=True)
            col.label(text="{} ({})".format(title, len(entries)))
            box = col.box().column(align=True)
            for text, icon in entries[:30]:
                box.label(text=text, icon=icon, translate=False)
            if len(entries) > 30:
                box.label(text="and {} more".format(len(entries) - 30))


register, unregister = bpy.utils.register_classes_factory((
    ATOMIC_PT_viewer_item,
    ATOMIC_PT_viewer_properties,
    ATOMIC_PT_viewer_users,
))
