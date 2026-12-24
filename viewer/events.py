# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""Mouse and keyboard input of the viewer."""

import bpy

from . import canvas
from . import drag
from . import draw
from . import state


class ViewerOperator:
    """An operator that only responds in the main region of the viewer."""
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return state.is_viewer(context.area) \
            and context.region is not None \
            and context.region.type == 'WINDOW'


def run(operator, report, **properties):
    """Call another operator so that it can be undone."""
    module, _, name = operator.partition(".")
    function = getattr(getattr(bpy.ops, module), name)
    if not function.poll():
        return
    try:
        function('INVOKE_DEFAULT', True, **properties)
    except RuntimeError as error:
        report({'WARNING'}, str(error).strip())


def _select_item(uid, extend, toggle):
    snap = state.snap
    if extend and snap.anchor:
        uids = [row.uid for row in state.visible()]
        if snap.anchor in uids and uid in uids:
            first, last = sorted((uids.index(snap.anchor), uids.index(uid)))
            snap.selection |= set(uids[first:last + 1])
            snap.active = uid
            state.tag_redraw()
            return
    if toggle or extend:
        snap.selection ^= {uid}
        snap.anchor = uid
        if uid in snap.selection:
            snap.active = uid
        elif snap.active == uid:
            snap.active = next(iter(snap.selection), 0)
        state.tag_redraw()
        return
    state.select([uid])


class ATOMIC_OT_viewer_click(ViewerOperator, bpy.types.Operator):
    """Click in the data viewer"""
    bl_idname = "atomic.viewer_click"
    bl_label = "Click"

    button: bpy.props.EnumProperty(items=[
        ('LEFT', "Left", ""), ('DOUBLE', "Double", ""),
        ('RIGHT', "Right", "")])

    def invoke(self, context, event):
        hit = canvas.hit_at(
            context.region, event.mouse_region_x, event.mouse_region_y)
        if hit is None:
            return {'PASS_THROUGH'}
        settings = state.settings()

        if self.button == 'RIGHT':
            if hit.action == 'ITEM':
                if hit.value not in state.snap.selection:
                    state.select([hit.value])
                bpy.ops.wm.call_menu(name="ATOMIC_MT_viewer_context")
            return {'FINISHED'}

        if hit.action == 'ITEM':
            if self.button == 'DOUBLE' and not (event.shift or event.ctrl):
                state.select([hit.value])
                run("atomic.viewer_rename", self.report)
            else:
                _select_item(
                    hit.value, event.shift, event.ctrl or event.oskey)
                if not (event.shift or event.ctrl or event.oskey) \
                        and settings.category in drag.DRAGGABLE:
                    run("atomic.viewer_drag_item", self.report, uid=hit.value)
        elif hit.action == 'BACKGROUND':
            state.select(())
        elif hit.action == 'CATEGORY':
            settings.category = hit.value
        elif hit.action == 'FILTER':
            settings.filter = hit.value
        elif hit.action == 'LAYOUT':
            settings.layout = hit.value
        elif hit.action == 'OPERATOR':
            run(hit.value, self.report)
        elif hit.action == 'MENU':
            bpy.ops.wm.call_menu(name=hit.value)
        elif hit.action == 'SEARCH':
            bpy.ops.atomic.viewer_search('INVOKE_DEFAULT')
        elif hit.action == 'CLEAR_SEARCH':
            settings.search = ""
        elif hit.action == 'SCROLLBAR':
            bpy.ops.atomic.viewer_drag('INVOKE_DEFAULT', scrollbar=True)
        return {'FINISHED'}


class ATOMIC_OT_viewer_hover(ViewerOperator, bpy.types.Operator):
    """Highlight what is under the mouse"""
    bl_idname = "atomic.viewer_hover"
    bl_label = "Hover"

    def invoke(self, context, event):
        region = context.region
        hit = canvas.hit_at(
            region, event.mouse_region_x, event.mouse_region_y)
        value = (hit.action, hit.value) if hit else None
        if canvas.hover.get(region.as_pointer()) != value:
            canvas.hover[region.as_pointer()] = value
            region.tag_redraw()
        return {'PASS_THROUGH'}


def _scroll(amount):
    snap = state.snap
    snap.scroll = min(max(snap.scroll + amount, 0.0), snap.scroll_max)
    state.tag_redraw()


class ATOMIC_OT_viewer_scroll(ViewerOperator, bpy.types.Operator):
    """Scroll the list, or change the size of the cards"""
    bl_idname = "atomic.viewer_scroll"
    bl_label = "Scroll"

    direction: bpy.props.IntProperty()
    zoom: bpy.props.BoolProperty()

    def invoke(self, context, event):
        if event.type == 'TRACKPADPAN':
            _scroll(event.mouse_y - event.mouse_prev_y)
        elif self.zoom:
            state.settings().card_size -= 16 * self.direction
        else:
            _scroll(self.direction * 90 * draw.ui_scale())
        return {'FINISHED'}


class ATOMIC_OT_viewer_drag(ViewerOperator, bpy.types.Operator):
    """Scroll by dragging"""
    bl_idname = "atomic.viewer_drag"
    bl_label = "Drag"

    scrollbar: bpy.props.BoolProperty(options={'SKIP_SAVE'})

    def invoke(self, context, event):
        body = canvas.geometry.get(context.region.as_pointer())
        if body is None or not state.snap.scroll_max:
            return {'CANCELLED'}
        self.y = event.mouse_y
        self.start = state.snap.scroll
        # the list moves with the mouse, or as the scrollbar demands
        self.factor = 1.0
        if self.scrollbar:
            self.factor = -(state.snap.scroll_max + body[3]) / body[3]
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            state.snap.scroll = self.start
            _scroll((event.mouse_y - self.y) * self.factor)
        elif event.value == 'RELEASE' or event.type in {'ESC', 'RIGHTMOUSE'}:
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


class ATOMIC_OT_viewer_search(ViewerOperator, bpy.types.Operator):
    """Search by name"""
    bl_idname = "atomic.viewer_search"
    bl_label = "Search"

    def invoke(self, context, event):
        if state.snap.typing:
            return {'CANCELLED'}
        state.snap.typing = True
        state.tag_redraw()
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def finish(self):
        state.snap.typing = False
        state.tag_redraw()
        return {'FINISHED'}

    def cancel(self, context):
        self.finish()

    def modal(self, context, event):
        settings = state.settings()
        # opening another file or closing the viewer ends the search
        if not state.snap.typing or not state.is_viewer(context.area):
            return self.finish()

        if event.type in {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'}:
            if event.value != 'PRESS':
                return {'RUNNING_MODAL'}
            region = context.region
            hit = canvas.hit_at(
                region, event.mouse_x - region.x, event.mouse_y - region.y)
            if hit and hit.action == 'SEARCH':
                return {'RUNNING_MODAL'}
            # let the click do what it would do otherwise
            self.finish()
            return {'FINISHED', 'PASS_THROUGH'}
        if event.value != 'PRESS':
            return {'PASS_THROUGH'}

        if event.type in {'RET', 'NUMPAD_ENTER', 'TAB'}:
            return self.finish()
        if event.type == 'ESC':
            settings.search = ""
            return self.finish()
        if event.type == 'BACK_SPACE':
            query = settings.search
            settings.search = query.rstrip().rpartition(" ")[0] \
                if event.ctrl else query[:-1]
        elif event.type == 'V' and (event.ctrl or event.oskey):
            pasted = context.window_manager.clipboard.splitlines()
            settings.search += pasted[0] if pasted else ""
        elif event.unicode and event.unicode.isprintable() \
                and not (event.ctrl or event.alt or event.oskey):
            settings.search += event.unicode
        elif event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}


class ATOMIC_OT_viewer_select(ViewerOperator, bpy.types.Operator):
    """Change the selection with the keyboard"""
    bl_idname = "atomic.viewer_select"
    bl_label = "Select"

    action: bpy.props.EnumProperty(items=[
        ('ALL', "All", ""), ('NONE', "None", ""),
        ('LEFT', "Left", ""), ('RIGHT', "Right", ""),
        ('UP', "Up", ""), ('DOWN', "Down", "")])

    def execute(self, context):
        uids = [row.uid for row in state.visible()]
        if self.action == 'ALL':
            if uids:
                state.select(uids, state.snap.active or uids[0])
        elif self.action == 'NONE':
            state.select(())
        elif uids:
            columns = state.snap.columns
            step = {'LEFT': -1, 'RIGHT': 1,
                    'UP': -columns, 'DOWN': columns}[self.action]
            if state.snap.active in uids:
                index = uids.index(state.snap.active) + step
                if not 0 <= index < len(uids):
                    return {'FINISHED'}
            else:
                index = 0
            state.select([uids[index]], reveal=True)
        return {'FINISHED'}


# -- menus -----------------------------------------------------------------

class ATOMIC_MT_viewer_context(bpy.types.Menu):
    bl_idname = "ATOMIC_MT_viewer_context"
    bl_label = "Data-Block"

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_DEFAULT'
        layout.operator("atomic.viewer_rename", icon='GREASEPENCIL')
        layout.operator("atomic.viewer_duplicate", icon='DUPLICATE')
        layout.operator("atomic.viewer_fake_user", icon='FAKE_USER_ON')
        layout.operator("atomic.viewer_replace", icon='UV_SYNC_SELECT')
        layout.separator()
        text = "Set as World of the Scene" \
            if state.category().key == "worlds" else "Assign to Selection"
        layout.operator("atomic.viewer_use", text=text, icon='CHECKMARK')
        layout.operator(
            "atomic.viewer_select_users", icon='RESTRICT_SELECT_OFF')
        layout.separator()
        layout.operator("atomic.viewer_delete", icon='TRASH')


class ATOMIC_MT_viewer_sort(bpy.types.Menu):
    bl_idname = "ATOMIC_MT_viewer_sort"
    bl_label = "Sort By"

    def draw(self, context):
        self.layout.props_enum(state.settings(), "sort")


# -- keymap ----------------------------------------------------------------

_KEYS = (
    ("atomic.viewer_click", 'LEFTMOUSE', 'PRESS', {}, {"button": 'LEFT'}),
    ("atomic.viewer_click", 'LEFTMOUSE', 'PRESS', {"shift": True},
     {"button": 'LEFT'}),
    ("atomic.viewer_click", 'LEFTMOUSE', 'PRESS', {"ctrl": True},
     {"button": 'LEFT'}),
    ("atomic.viewer_click", 'LEFTMOUSE', 'PRESS', {"oskey": True},
     {"button": 'LEFT'}),
    ("atomic.viewer_click", 'LEFTMOUSE', 'DOUBLE_CLICK', {},
     {"button": 'DOUBLE'}),
    ("atomic.viewer_click", 'RIGHTMOUSE', 'PRESS', {}, {"button": 'RIGHT'}),
    ("atomic.viewer_hover", 'MOUSEMOVE', 'ANY', {"any": True}, {}),
    ("atomic.viewer_scroll", 'WHEELUPMOUSE', 'PRESS', {}, {"direction": -1}),
    ("atomic.viewer_scroll", 'WHEELDOWNMOUSE', 'PRESS', {}, {"direction": 1}),
    ("atomic.viewer_scroll", 'WHEELUPMOUSE', 'PRESS', {"ctrl": True},
     {"direction": -1, "zoom": True}),
    ("atomic.viewer_scroll", 'WHEELDOWNMOUSE', 'PRESS', {"ctrl": True},
     {"direction": 1, "zoom": True}),
    ("atomic.viewer_scroll", 'TRACKPADPAN', 'ANY', {}, {}),
    ("atomic.viewer_drag", 'MIDDLEMOUSE', 'PRESS', {}, {}),
    ("atomic.viewer_search", 'F', 'PRESS', {"ctrl": True}, {}),
    ("atomic.viewer_select", 'A', 'PRESS', {}, {"action": 'ALL'}),
    ("atomic.viewer_select", 'A', 'PRESS', {"ctrl": True},
     {"action": 'ALL'}),
    ("atomic.viewer_select", 'A', 'PRESS', {"alt": True},
     {"action": 'NONE'}),
    ("atomic.viewer_select", 'ESC', 'PRESS', {}, {"action": 'NONE'}),
    ("atomic.viewer_select", 'LEFT_ARROW', 'PRESS', {}, {"action": 'LEFT'}),
    ("atomic.viewer_select", 'RIGHT_ARROW', 'PRESS', {},
     {"action": 'RIGHT'}),
    ("atomic.viewer_select", 'UP_ARROW', 'PRESS', {}, {"action": 'UP'}),
    ("atomic.viewer_select", 'DOWN_ARROW', 'PRESS', {}, {"action": 'DOWN'}),
    ("atomic.viewer_run", 'X', 'PRESS', {},
     {"operator": "atomic.viewer_delete"}),
    ("atomic.viewer_run", 'DEL', 'PRESS', {},
     {"operator": "atomic.viewer_delete"}),
    ("atomic.viewer_run", 'F2', 'PRESS', {},
     {"operator": "atomic.viewer_rename"}),
    ("atomic.viewer_run", 'D', 'PRESS', {"shift": True},
     {"operator": "atomic.viewer_duplicate"}),
    ("atomic.viewer_run", 'F', 'PRESS', {},
     {"operator": "atomic.viewer_fake_user"}),
    ("atomic.viewer_run", 'A', 'PRESS', {"shift": True},
     {"operator": "atomic.viewer_add"}),
)

# Blender handles these keymaps before the one of the node editor, so its own
# use of these keys has to be overruled there
_KEYMAP_OF = {
    'WHEELUPMOUSE': "View2D",
    'WHEELDOWNMOUSE': "View2D",
    'TRACKPADPAN': "View2D",
    'MIDDLEMOUSE': "View2D",
    'LEFT_ARROW': "Frames",
    'RIGHT_ARROW': "Frames",
    'UP_ARROW': "Frames",
    'DOWN_ARROW': "Frames",
}


class ATOMIC_OT_viewer_run(ViewerOperator, bpy.types.Operator):
    """Run an action of the viewer"""
    # a detour, so that the keys don't do anything in other node editors
    bl_idname = "atomic.viewer_run"
    bl_label = "Run Action"

    operator: bpy.props.StringProperty()

    def execute(self, context):
        run(self.operator, self.report)
        return {'FINISHED'}


_classes = (
    ATOMIC_OT_viewer_click,
    ATOMIC_OT_viewer_hover,
    ATOMIC_OT_viewer_scroll,
    ATOMIC_OT_viewer_drag,
    ATOMIC_OT_viewer_search,
    ATOMIC_OT_viewer_select,
    ATOMIC_OT_viewer_run,
    ATOMIC_MT_viewer_context,
    ATOMIC_MT_viewer_sort,
)
_keymap_items = []


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)

    keyconfig = bpy.context.window_manager.keyconfigs.addon
    if keyconfig is None:
        return
    keymaps = {
        name: keyconfig.keymaps.new(name=name, space_type=space)
        for name, space in (("Node Editor", 'NODE_EDITOR'),
                            ("View2D", 'EMPTY'), ("Frames", 'EMPTY'))}
    for idname, key, value, modifiers, properties in _KEYS:
        keymap = keymaps[_KEYMAP_OF.get(key, "Node Editor")]
        item = keymap.keymap_items.new(
            idname, key, value, repeat='ARROW' in key, **modifiers)
        for name, setting in properties.items():
            setattr(item.properties, name, setting)
        _keymap_items.append((keymap, item))


def unregister():
    for keymap, item in _keymap_items:
        keymap.keymap_items.remove(item)
    _keymap_items.clear()
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
