# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""What the viewer shows: settings, selection and a snapshot of the data.

References to data-blocks become invalid on undo or when they are removed,
so none are kept: everything refers to the session_uid of a data-block.
"""

import re
from typing import NamedTuple

import bpy
from bpy.app.handlers import persistent

from .. import config
from .. import data
from ..stats import missing
from ..stats import unnamed
from ..stats import unused

TREE_TYPE = "AtomicViewerTree"

FILTERS = (
    ('ALL', "All"),
    ('UNUSED', "Unused"),
    ('MISSING', "Missing"),
    ('FAKE', "Fake User"),
    ('UNNAMED', "Unnamed"),
)


class Row(NamedTuple):
    uid: int
    name: str
    info: str
    users: int
    unused: bool
    missing: bool
    fake: bool
    linked: bool
    asset: bool
    unnamed: bool


class Snapshot:
    """Everything that is shown and isn't a setting."""

    def __init__(self):
        self.token = None       # identifies the state of the data
        self.rows = []          # all rows of the active category
        self.counts = {}        # {filter: number of rows that pass it}
        self.totals = {}        # {category key: number of data-blocks}
        self.unused = {}        # {category key: number of unused ones}
        self.visible = []       # rows after filtering and sorting
        self.visible_key = None
        self.sections = {}      # {uid: where the data-block is used}
        self.selection = set()
        self.active = 0         # uid of the data-block in the sidebar
        self.anchor = 0         # start of a range selection
        self.scroll = 0.0
        self.scroll_max = 0.0
        self.columns = 1        # of the grid, for the arrow keys
        self.typing = False     # the search field has the focus
        self.reveal = 0         # uid to scroll to on the next redraw


snap = Snapshot()


def tag_redraw(_self=None, _context=None):
    for area in viewer_areas():
        area.tag_redraw()


def _view_changed(self, context):
    snap.scroll = 0.0
    tag_redraw()


def _category_changed(self, context):
    snap.selection.clear()
    snap.active = snap.anchor = 0
    snap.token = None
    _view_changed(self, context)


class ATOMIC_PG_viewer(bpy.types.PropertyGroup):
    category: bpy.props.EnumProperty(
        name="Category",
        items=[(c.key, c.label, c.label) for c in data.CATEGORIES],
        default="materials",
        update=_category_changed,
    )
    filter: bpy.props.EnumProperty(
        name="Filter",
        items=[(enum, label, "") for enum, label in FILTERS],
        update=_view_changed,
    )
    sort: bpy.props.EnumProperty(
        name="Sort By",
        items=[
            ('NAME', "Name", "Alphabetically"),
            ('USERS', "Users", "Most used first"),
            ('STATUS', "Status", "Missing and unused first"),
        ],
        update=_view_changed,
    )
    layout: bpy.props.EnumProperty(
        name="Layout",
        items=[('GRID', "Grid", "Cards"), ('LIST', "List", "Rows")],
        update=_view_changed,
    )
    search: bpy.props.StringProperty(name="Search", update=_view_changed)
    card_size: bpy.props.IntProperty(
        name="Card Size", default=132, min=88, max=240, update=tag_redraw)


class AtomicViewerTree(bpy.types.NodeTree):
    """Browse, edit, add and remove data-blocks"""
    bl_idname = TREE_TYPE
    bl_label = "Atomic Data Viewer"
    bl_icon = 'VIEWZOOM'

    @classmethod
    def poll(cls, context):
        return True


def settings():
    return bpy.context.window_manager.atomic_viewer


def category():
    return data.BY_KEY[settings().category]


def is_viewer(area):
    return area is not None and area.type == 'NODE_EDITOR' \
        and area.ui_type == TREE_TYPE


def viewer_areas():
    return [area for window in bpy.context.window_manager.windows
            for area in window.screen.areas if is_viewer(area)]


# -- data-blocks -----------------------------------------------------------

def items():
    """Return {uid: data-block} of the active category."""
    return {item.session_uid: item for item in category().data
            if not data.is_reserved(item)}


def active():
    return items().get(snap.active)


def selected():
    """Selected data-blocks, in the order in which they are shown."""
    available = items()
    return [available[row.uid] for row in visible()
            if row.uid in snap.selection and row.uid in available]


def select(uids, active_uid=None, reveal=False):
    snap.selection = set(uids)
    if active_uid is None:
        active_uid = next(iter(uids), 0)
    snap.active = snap.anchor = active_uid
    if reveal:
        snap.reveal = active_uid
    tag_redraw()


def info(item):
    """A short description of a data-block."""
    kind = item.id_type
    if kind == 'IMAGE':
        if item.source == 'GENERATED':
            return "{} \u00d7 {} px".format(
                item.generated_width, item.generated_height)
        extension = bpy.path.basename(item.filepath).rpartition(".")[2]
        parts = [extension.upper()[:5] or item.source.title()]
        if item.packed_files:
            parts.append("Packed")
        return "  ".join(parts)
    if kind == 'COLLECTION':
        return "{} objects".format(len(item.all_objects))
    if kind == 'MATERIAL':
        return "{} nodes".format(
            len(item.node_tree.nodes) if item.node_tree else 0)
    if kind == 'LIGHT':
        return item.bl_rna.properties["type"].enum_items[item.type].name
    if kind == 'NODETREE':
        return "{}  {} nodes".format(item.type.title(), len(item.nodes))
    if kind == 'PARTICLE':
        return "{}  {}".format(item.type.title(), item.count)
    if kind == 'TEXTURE':
        return item.bl_rna.properties["type"].enum_items[item.type].name
    if kind == 'WORLD':
        return "{} nodes".format(
            len(item.node_tree.nodes) if item.node_tree else 0)
    return ""


# -- snapshot --------------------------------------------------------------

def _make_token():
    return (
        settings().category,
        config.include_fake_users(),
        tuple(
            (len(c.data), sum(item.users for item in c.data))
            for c in data.CATEGORIES),
        tuple(
            (item.session_uid, item.name_full, item.use_fake_user)
            for item in category().data),
    )


def _scan():
    user_map = bpy.data.user_map()
    unused_uids = set()
    for c in data.CATEGORIES:
        found = unused.find_unused((c,), user_map)[c.key]
        snap.unused[c.key] = len(found)
        snap.totals[c.key] = len(data.removable(c))
        if c == category():
            unused_uids = {item.session_uid for item in found}

    missing_uids = set()
    if category().key == "images":
        missing_uids = {item.session_uid for item in missing.images()}

    snap.rows = [
        Row(
            uid=uid,
            name=item.name_full,
            info=info(item),
            users=item.users - int(item.use_fake_user),
            unused=uid in unused_uids,
            missing=uid in missing_uids,
            fake=item.use_fake_user,
            linked=item.library is not None,
            asset=item.asset_data is not None,
            unnamed=unnamed.is_unnamed(item, category().default_names),
        )
        for uid, item in items().items()
    ]
    snap.counts = {
        name: sum(matches(row, name) for row in snap.rows)
        for name, _label in FILTERS}
    available = {row.uid for row in snap.rows}
    snap.selection &= available
    if snap.active not in available:
        snap.active = snap.anchor = 0
    snap.sections.clear()
    snap.visible_key = None


def refresh():
    """Update the snapshot if the data changed. Return whether it did."""
    token = _make_token()
    if token == snap.token:
        return False
    snap.token = token
    _scan()
    return True


def invalidate():
    snap.token = None
    tag_redraw()


_FILTER_FIELDS = {
    'UNUSED': "unused",
    'MISSING': "missing",
    'FAKE': "fake",
    'UNNAMED': "unnamed",
}


def matches(row, name):
    return name == 'ALL' or getattr(row, _FILTER_FIELDS[name])


def _natural(row):
    return [int(part) if part.isdigit() else part
            for part in re.split(r"(\d+)", row.name.casefold())]


_SORT_KEYS = {
    'NAME': _natural,
    'USERS': lambda row: (-row.users, _natural(row)),
    'STATUS': lambda row: (not row.missing, not row.unused, _natural(row)),
}


def visible():
    """Rows that pass the filter and the search, sorted."""
    if snap.token is None:
        refresh()
    s = settings()
    key = (s.filter, s.search, s.sort, s.category)
    if key != snap.visible_key:
        words = s.search.casefold().split()
        snap.visible = sorted(
            (row for row in snap.rows if matches(row, s.filter)
             and all(word in row.name.casefold() for word in words)),
            key=_SORT_KEYS[s.sort])
        snap.visible_key = key
    return snap.visible


# -- updates ---------------------------------------------------------------

def _poll_changes():
    """Notice changes that were made outside of the viewer."""
    from . import thumbs

    if not viewer_areas():
        thumbs.clear()
        return 1.0
    if refresh():
        tag_redraw()
    return 0.15 if thumbs.pump() else 0.5


@persistent
def _on_load(_filepath=None):
    from . import thumbs

    snap.__init__()
    thumbs.clear()


@persistent
def _on_undo(_scene=None, _depsgraph=None):
    invalidate()


def register():
    bpy.utils.register_class(ATOMIC_PG_viewer)
    bpy.utils.register_class(AtomicViewerTree)
    bpy.types.WindowManager.atomic_viewer = bpy.props.PointerProperty(
        type=ATOMIC_PG_viewer)
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.handlers.undo_post.append(_on_undo)
    bpy.app.handlers.redo_post.append(_on_undo)
    if not bpy.app.background:
        bpy.app.timers.register(
            _poll_changes, first_interval=0.5, persistent=True)


def unregister():
    from . import thumbs

    if bpy.app.timers.is_registered(_poll_changes):
        bpy.app.timers.unregister(_poll_changes)
    bpy.app.handlers.redo_post.remove(_on_undo)
    bpy.app.handlers.undo_post.remove(_on_undo)
    bpy.app.handlers.load_post.remove(_on_load)
    thumbs.clear()
    # don't leave a window with an undefined editor behind
    for area in viewer_areas():
        area.ui_type = 'ShaderNodeTree'
    snap.__init__()
    del bpy.types.WindowManager.atomic_viewer
    bpy.utils.unregister_class(AtomicViewerTree)
    bpy.utils.unregister_class(ATOMIC_PG_viewer)
