# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Operators of the viewer. They act on the data-blocks selected in it."""

import functools
import os

import bpy
from bpy_extras.io_utils import ImportHelper

from .. import data
from ..ops.main_ops import RemoveDialog
from ..stats import users
from . import scene
from . import sidebar
from . import state
from . import thumbs


class SelectionOperator:
    """An operator that needs a selection and can be undone."""

    @classmethod
    def poll(cls, context):
        return bool(state.snap.selection)


def _reveal(items):
    """Select new data-blocks and make sure that they are visible."""
    settings = state.settings()
    state.invalidate()
    uids = [item.session_uid for item in items]
    if not set(uids) <= {row.uid for row in state.visible()}:
        settings.filter = 'ALL'
        settings.search = ""
    state.select(uids, reveal=True)


def _show_sidebar_tab(attempts):
    """Select the tab of the viewer, which exists after the first redraw."""
    for area in state.viewer_areas():
        for region in area.regions:
            if region.type == 'UI':
                try:
                    region.active_panel_category = sidebar.CATEGORY
                except (AttributeError, TypeError):
                    attempts.append(None)
                    return 0.05 if len(attempts) < 40 else None
    return None


class ATOMIC_OT_viewer_open(bpy.types.Operator):
    """Open a window to browse, edit, add and remove data-blocks"""
    bl_idname = "atomic.viewer_open"
    bl_label = "Open Data Viewer"

    category: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def execute(self, context):
        if self.category in data.BY_KEY:
            state.settings().category = self.category

        if not state.viewer_areas():
            windows = set(context.window_manager.windows)
            bpy.ops.wm.window_new()
            window = next(w for w in context.window_manager.windows
                          if w not in windows)
            area = window.screen.areas[0]
            area.ui_type = state.TREE_TYPE
            space = area.spaces.active
            # the viewer draws its own toolbar
            space.show_region_header = False
            space.show_region_toolbar = False
            space.show_region_ui = True
            bpy.app.timers.register(
                functools.partial(_show_sidebar_tab, []), first_interval=0.05)

        state.invalidate()
        return {'FINISHED'}


class ATOMIC_OT_viewer_refresh(bpy.types.Operator):
    """Update the list and the thumbnails"""
    bl_idname = "atomic.viewer_refresh"
    bl_label = "Refresh"

    def execute(self, context):
        thumbs.clear()
        state.invalidate()
        return {'FINISHED'}


def _enum_items(type_name, property_name="type"):
    rna = getattr(bpy.types, type_name).bl_rna
    return [(item.identifier, item.name, item.description, item.icon, index)
            for index, item in enumerate(
                rna.properties[property_name].enum_items)
            if item.identifier != 'NONE']


class ATOMIC_OT_viewer_add(bpy.types.Operator):
    """Add a new data-block of this category"""
    bl_idname = "atomic.viewer_add"
    bl_label = "Add Data-Block"
    bl_options = {'UNDO'}

    name: bpy.props.StringProperty(name="Name", options={'SKIP_SAVE'})
    keep: bpy.props.BoolProperty(
        name="Fake User",
        description="Keep the data-block even if nothing uses it. Without "
                    "users it isn't saved",
        default=True,
    )
    use: bpy.props.BoolProperty(
        name="Use in Scene",
        description="Add an object, or set the world of the scene",
        default=False,
        options={'SKIP_SAVE'},
    )
    width: bpy.props.IntProperty(
        name="Width", default=1024, min=1, max=16384, subtype='PIXEL')
    height: bpy.props.IntProperty(
        name="Height", default=1024, min=1, max=16384, subtype='PIXEL')
    color: bpy.props.FloatVectorProperty(
        name="Color", subtype='COLOR', size=4, min=0, max=1,
        default=(0.0, 0.0, 0.0, 1.0))
    pattern: bpy.props.EnumProperty(
        name="Generated Type",
        items=[('BLANK', "Blank", ""), ('UV_GRID', "UV Grid", ""),
               ('COLOR_GRID', "Color Grid", "")])
    shape: bpy.props.EnumProperty(
        name="Shape",
        items=[(key, label, "", icon, index) for index, (
            key, (label, icon, _create)) in enumerate(scene.SHAPES.items())])
    light_type: bpy.props.EnumProperty(
        name="Type", items=_enum_items("Light"))
    texture_type: bpy.props.EnumProperty(
        name="Type", items=_enum_items("Texture"))
    tree_type: bpy.props.EnumProperty(
        name="Type",
        items=[
            ('ShaderNodeTree', "Shader", "", 'NODE_MATERIAL', 0),
            ('GeometryNodeTree', "Geometry", "", 'GEOMETRY_NODES', 1),
            ('CompositorNodeTree', "Compositor", "", 'NODE_COMPOSITING', 2),
            ('TextureNodeTree', "Texture", "", 'NODE_TEXTURE', 3),
        ])

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        key = state.category().key

        layout.prop(self, "name")
        if key == "images":
            col = layout.column(align=True)
            col.prop(self, "width")
            col.prop(self, "height")
            layout.prop(self, "pattern")
            if self.pattern == 'BLANK':
                layout.prop(self, "color")
        elif key == "lights":
            layout.prop(self, "light_type")
        elif key == "meshes":
            layout.prop(self, "shape")
        elif key == "textures":
            layout.prop(self, "texture_type")
        elif key == "node_groups":
            layout.prop(self, "tree_type")

        if key in {"lights", "meshes", "worlds"}:
            layout.prop(self, "use")
        if key != "collections":
            layout.prop(self, "keep")

    def invoke(self, context, event):
        self.name = state.category().singular.title()
        return context.window_manager.invoke_props_dialog(
            self, title="New " + state.category().singular.title(),
            confirm_text="Add")

    def execute(self, context):
        category = state.category()
        key = category.key
        name = self.name.strip() or category.singular.title()

        if key == "images":
            item = bpy.data.images.new(
                name, self.width, self.height, alpha=self.color[3] < 1.0)
            item.generated_color = self.color
            item.generated_type = self.pattern
        elif key == "lights":
            item = bpy.data.lights.new(name, self.light_type)
            if self.use:
                obj = bpy.data.objects.new(name, item)
                obj.location = context.scene.cursor.location
                context.scene.collection.objects.link(obj)
        elif key == "meshes":
            item = scene.new_mesh(name, self.shape)
            if self.use:
                if scene.is_editing(context.window):
                    self.report({'WARNING'}, "Objects can only be added in "
                                "Object Mode. Added the mesh without one")
                else:
                    scene.add_object(
                        context.window, item, context.scene.cursor.location)
        elif key == "textures":
            item = bpy.data.textures.new(name, self.texture_type)
        elif key == "node_groups":
            item = bpy.data.node_groups.new(name, self.tree_type)
            if self.tree_type == 'GeometryNodeTree':
                self.setup_geometry(item)
        else:
            item = category.data.new(name)
            if key == "collections":
                context.scene.collection.children.link(item)
            elif key == "worlds" and self.use:
                context.scene.world = item

        if key != "collections":
            item.use_fake_user = self.keep
        _reveal([item])
        self.report({'INFO'}, "Added {}".format(item.name))
        return {'FINISHED'}

    @staticmethod
    def setup_geometry(tree):
        # without these it couldn't be used as a modifier
        tree.is_modifier = True
        for direction in ('INPUT', 'OUTPUT'):
            tree.interface.new_socket(
                "Geometry", in_out=direction,
                socket_type='NodeSocketGeometry')
        start = tree.nodes.new("NodeGroupInput")
        end = tree.nodes.new("NodeGroupOutput")
        start.location.x, end.location.x = -200, 200
        tree.links.new(start.outputs[0], end.inputs[0])


class ATOMIC_OT_viewer_load_images(bpy.types.Operator, ImportHelper):
    """Load images from files"""
    bl_idname = "atomic.viewer_load_images"
    bl_label = "Load Images"
    bl_options = {'UNDO'}

    files: bpy.props.CollectionProperty(
        type=bpy.types.OperatorFileListElement,
        options={'HIDDEN', 'SKIP_SAVE'})
    directory: bpy.props.StringProperty(subtype='DIR_PATH')
    filter_image: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    filter_movie: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    filter_folder: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    keep: bpy.props.BoolProperty(
        name="Fake User", default=True,
        description="Keep the images even if nothing uses them")

    def execute(self, context):
        names = [file.name for file in self.files if file.name]
        paths = [os.path.join(self.directory, name) for name in names] \
            or [self.filepath]
        loaded = []
        for path in paths:
            try:
                image = bpy.data.images.load(path, check_existing=True)
            except RuntimeError as error:
                self.report({'WARNING'}, str(error).strip())
                continue
            if self.keep:
                image.use_fake_user = True
            loaded.append(image)
        if not loaded:
            return {'CANCELLED'}
        state.settings().category = "images"
        _reveal(loaded)
        self.report({'INFO'}, "Loaded {} image(s)".format(len(loaded)))
        return {'FINISHED'}


def _move_contents_up(collections):
    """Link what is in collections to their parents.

    Otherwise the objects would vanish from the scene, and from the file as
    soon as it's saved.
    """
    parents = [scene.collection for scene in bpy.data.scenes]
    parents.extend(bpy.data.collections)
    for collection in collections:
        for parent in parents:
            if not parent.is_editable \
                    or collection not in parent.children.values():
                continue
            objects = set(parent.objects)
            children = set(parent.children)
            for obj in collection.objects:
                if obj not in objects:
                    parent.objects.link(obj)
            for child in collection.children:
                if child not in children:
                    parent.children.link(child)


class ATOMIC_OT_viewer_delete(
        SelectionOperator, RemoveDialog, bpy.types.Operator):
    """Remove the selected data-blocks from the project"""
    bl_idname = "atomic.viewer_delete"
    bl_label = "Delete"
    bl_options = {'UNDO'}

    used = 0

    def categories(self, context):
        return (state.category(),)

    def collect(self, context):
        return {state.category().key: state.selected()}

    def draw(self, context):
        if self.used:
            box = self.layout.box()
            box.alert = True
            box.label(text="{} of them in use!".format(self.used),
                      icon='ERROR')
        super().draw(context)
        key = state.category().key
        if key == "meshes" and self.used:
            self.layout.label(
                text="The objects that use them are removed as well",
                icon='INFO')
        elif key == "collections":
            self.layout.label(
                text="Their objects are moved to the parent collection",
                icon='INFO')

    def invoke(self, context, event):
        self.used = sum(
            1 for row in state.visible()
            if row.uid in state.snap.selection
            and row.users and not row.unused)
        return super().invoke(context, event)

    def execute(self, context):
        if state.category().key == "collections":
            _move_contents_up(state.selected())
        result = super().execute(context)
        state.select(())
        state.invalidate()
        return result


class ATOMIC_OT_viewer_rename(SelectionOperator, bpy.types.Operator):
    """Rename the selected data-blocks"""
    bl_idname = "atomic.viewer_rename"
    bl_label = "Rename"
    bl_options = {'UNDO'}

    name: bpy.props.StringProperty(name="Name", options={'SKIP_SAVE'})
    find: bpy.props.StringProperty(name="Find", options={'SKIP_SAVE'})
    replace: bpy.props.StringProperty(name="Replace", options={'SKIP_SAVE'})
    prefix: bpy.props.StringProperty(name="Prefix", options={'SKIP_SAVE'})
    suffix: bpy.props.StringProperty(name="Suffix", options={'SKIP_SAVE'})

    def draw(self, context):
        layout = self.layout
        if len(state.snap.selection) == 1:
            layout.activate_init = True
            layout.prop(self, "name", text="", icon='GREASEPENCIL')
            return
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.label(text="{} data-blocks".format(len(state.snap.selection)))
        col = layout.column(align=True)
        col.prop(self, "find")
        col.prop(self, "replace")
        col = layout.column(align=True)
        col.prop(self, "prefix")
        col.prop(self, "suffix")

    def invoke(self, context, event):
        items = state.selected()
        if len(items) == 1:
            self.name = items[0].name
        return context.window_manager.invoke_props_dialog(
            self, width=300, confirm_text="Rename")

    def execute(self, context):
        items = [item for item in state.selected() if item.is_editable]
        if not items:
            self.report({'WARNING'}, "Linked data-blocks can't be renamed")
            return {'CANCELLED'}

        if len(items) == 1 and self.name.strip():
            items[0].name = self.name.strip()
        else:
            for item in items:
                name = item.name
                if self.find:
                    name = name.replace(self.find, self.replace)
                name = (self.prefix + name + self.suffix).strip()
                if name and name != item.name:
                    item.name = name
        state.invalidate()
        return {'FINISHED'}


class ATOMIC_OT_viewer_duplicate(SelectionOperator, bpy.types.Operator):
    """Duplicate the selected data-blocks"""
    bl_idname = "atomic.viewer_duplicate"
    bl_label = "Duplicate"
    bl_options = {'UNDO'}

    def execute(self, context):
        copies = []
        for item in state.selected():
            copy = item.copy()
            if copy.id_type == 'COLLECTION':
                context.scene.collection.children.link(copy)
            else:
                # it has no users yet and would be lost on saving
                copy.use_fake_user = True
            copies.append(copy)
        _reveal(copies)
        return {'FINISHED'}


class ATOMIC_OT_viewer_fake_user(SelectionOperator, bpy.types.Operator):
    """Keep the selected data-blocks even if nothing uses them"""
    bl_idname = "atomic.viewer_fake_user"
    bl_label = "Toggle Fake User"
    bl_options = {'UNDO'}

    def execute(self, context):
        items = [item for item in state.selected() if item.is_editable]
        if not items:
            self.report({'WARNING'}, "Linked data-blocks can't be changed")
            return {'CANCELLED'}
        value = not all(item.use_fake_user for item in items)
        for item in items:
            item.use_fake_user = value
        state.invalidate()
        return {'FINISHED'}


class ATOMIC_OT_viewer_replace(SelectionOperator, bpy.types.Operator):
    """Use another data-block wherever the selected ones are used"""
    bl_idname = "atomic.viewer_replace"
    bl_label = "Replace"
    bl_options = {'UNDO'}

    target: bpy.props.StringProperty(name="With", options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return super().poll(context) \
            and state.category().key != "collections"

    def draw(self, context):
        self.layout.label(text="Replace {} data-block(s) with:".format(
            len(state.snap.selection)))
        self.layout.prop_search(
            self, "target", bpy.data, state.category().key, text="")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(
            self, width=300, confirm_text="Replace")

    def execute(self, context):
        target = data.find(state.category(), self.target)
        items = [item for item in state.selected() if item != target]
        if target is None or not items:
            self.report({'WARNING'}, "Select another data-block")
            return {'CANCELLED'}
        for item in items:
            problem = users.replace_problem(item, target)
            if problem:
                self.report({'WARNING'}, problem)
                return {'CANCELLED'}
        for item in items:
            item.user_remap(target)
        state.invalidate()
        self.report({'INFO'}, "Replaced {} data-block(s) with {}".format(
            len(items), target.name))
        return {'FINISHED'}


class ATOMIC_OT_viewer_use(bpy.types.Operator):
    """Assign the active data-block to the selected objects or the scene"""
    bl_idname = "atomic.viewer_use"
    bl_label = "Assign to Selection"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return state.snap.active and state.category().key in {
            "materials", "lights", "meshes", "worlds", "node_groups"}

    def execute(self, context):
        item = state.active()
        if item is None:
            return {'CANCELLED'}
        if item.id_type == 'WORLD':
            context.scene.world = item
            state.invalidate()
            return {'FINISHED'}

        count = 0
        for obj in context.view_layer.objects.selected:
            if not obj.is_editable:
                continue
            if item.id_type in {'LIGHT', 'MESH'} \
                    and obj.type == item.id_type and obj.mode == 'OBJECT':
                obj.data = item
            elif item.id_type == 'MATERIAL' \
                    and not scene.material_problem(obj, item):
                scene.assign_material(obj, item)
            elif item.id_type == 'NODETREE' and item.type == 'GEOMETRY':
                modifier = obj.modifiers.new(item.name, 'NODES')
                if modifier is None:
                    continue
                modifier.node_group = item
            else:
                continue
            count += 1

        if not count:
            self.report({'WARNING'}, "No selected object can use this")
            return {'CANCELLED'}
        state.invalidate()
        self.report({'INFO'}, "Assigned to {} object(s)".format(count))
        return {'FINISHED'}


class ATOMIC_OT_viewer_select_users(SelectionOperator, bpy.types.Operator):
    """Select the objects of the scene that use the selected data-blocks"""
    bl_idname = "atomic.viewer_select_users"
    bl_label = "Select Objects"
    bl_options = {'UNDO'}

    def execute(self, context):
        objects = set()
        items = state.selected()
        if state.category().key == "collections":
            for item in items:
                objects.update(item.all_objects)
        else:
            objects = users.using_objects(items)
        layer_objects = context.view_layer.objects
        objects = [obj for obj in objects
                   if obj.name in layer_objects and obj.visible_get()]
        if not objects:
            self.report({'WARNING'}, "No visible object uses this")
            return {'CANCELLED'}
        for obj in list(layer_objects.selected):
            obj.select_set(False)
        for obj in objects:
            obj.select_set(True)
        layer_objects.active = objects[0]
        self.report({'INFO'}, "Selected {} object(s)".format(len(objects)))
        return {'FINISHED'}


class ATOMIC_OT_viewer_image_file(bpy.types.Operator):
    """Pack, unpack or reload the active image"""
    bl_idname = "atomic.viewer_image_file"
    bl_label = "Image File"
    bl_options = {'UNDO'}

    action: bpy.props.EnumProperty(items=[
        ('PACK', "Pack", "Store the image in the blend file"),
        ('UNPACK', "Unpack", "Store the image in a file next to the project"),
        ('RELOAD', "Reload", "Load the image from its file again"),
    ])

    @classmethod
    def description(cls, context, properties):
        return properties.bl_rna.properties["action"].enum_items[
            properties.action].description

    def execute(self, context):
        image = state.active()
        if image is None or image.id_type != 'IMAGE':
            return {'CANCELLED'}
        try:
            if self.action == 'PACK':
                image.pack()
            elif self.action == 'UNPACK':
                image.unpack(method='USE_LOCAL')
            else:
                image.reload()
        except RuntimeError as error:
            self.report({'ERROR'}, str(error).strip())
            return {'CANCELLED'}
        thumbs.forget([image.session_uid])
        state.invalidate()
        return {'FINISHED'}


register, unregister = bpy.utils.register_classes_factory((
    ATOMIC_OT_viewer_open,
    ATOMIC_OT_viewer_refresh,
    ATOMIC_OT_viewer_add,
    ATOMIC_OT_viewer_load_images,
    ATOMIC_OT_viewer_delete,
    ATOMIC_OT_viewer_rename,
    ATOMIC_OT_viewer_duplicate,
    ATOMIC_OT_viewer_fake_user,
    ATOMIC_OT_viewer_replace,
    ATOMIC_OT_viewer_use,
    ATOMIC_OT_viewer_select_users,
    ATOMIC_OT_viewer_image_file,
))
