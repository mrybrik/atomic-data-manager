# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""What the viewer shows: settings, selection and a snapshot of the data.

References to data-blocks become invalid on undo or when they are removed,
so none are kept: everything refers to the session_uid of a data-block.
"""

import re
from typing import NamedTuple

import bpy
import numpy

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
    key: tuple  # name and library path, to look up the data-block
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
        self.rows = {}          # {uid: row} of the active category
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
        self.dragging = None    # (name, x, y) of what is dragged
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
        items=[(c.key, c.label, c.label) for c in data.VIEWER_CATEGORIES],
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


def find(uid):
    """Return the data-block with that session_uid or None."""
    row = snap.rows.get(uid)
    if row is None:
        return None
    # much faster than going through all of them, but it may be renamed
    item = category().data.get(row.key)
    if item is not None and item.session_uid == row.uid:
        return item
    return items().get(row.uid)


def active():
    return find(snap.active)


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
    if kind in {'MATERIAL', 'WORLD'}:
        return "{} nodes".format(
            len(item.node_tree.nodes) if item.node_tree else 0)
    if kind in {'LIGHT', 'TEXTURE'}:
        return item.bl_rna.properties["type"].enum_items[item.type].name
    if kind == 'MESH':
        return "{:,} faces".format(len(item.polygons))
    if kind == 'NODETREE':
        return "{}  {} nodes".format(item.type.title(), len(item.nodes))
    if kind == 'PARTICLE':
        return "{}  {}".format(item.type.title(), item.count)
    return ""


# -- snapshot --------------------------------------------------------------

def _numbers(datablocks, name):
    values = numpy.empty(len(datablocks), numpy.int32)
    datablocks.foreach_get(name, values)
    return values.tobytes()


def _make_token():
    """Return something that changes if what is shown changes."""
    datablocks = category().data
    return (
        settings().category,
        config.include_fake_users(),
        [_numbers(c.data, "users") for c in data.VIEWER_CATEGORIES],
        _numbers(datablocks, "session_uid"),
        [item.name_full for item in datablocks],
        missing.version if category().key == "images" else None,
    )


def _scan():
    active_category = category()
    user_map = bpy.data.user_map()
    unused_uids = set()
    for c in data.VIEWER_CATEGORIES:
        found = unused.find_unused((c,), user_map)[c.key]
        snap.unused[c.key] = len(found)
        snap.totals[c.key] = len(c.data) if c.key != "images" \
            else len(data.removable(c))
        if c == active_category:
            unused_uids = {item.session_uid for item in found}

    missing_uids = set()
    if active_category.key == "images":
        missing_uids = {
            item.session_uid for item in missing.known_images()[0]}

    snap.rows = {
        uid: Row(
            uid=uid,
            key=(item.name, item.library.filepath if item.library else None),
            name=item.name_full,
            info=info(item),
            users=item.users - int(item.use_fake_user),
            unused=uid in unused_uids,
            missing=uid in missing_uids,
            fake=item.use_fake_user,
            linked=item.library is not None,
            asset=item.asset_data is not None,
            unnamed=unnamed.is_unnamed(item, active_category.default_names),
        )
        for uid, item in items().items()
    }
    snap.counts = {
        name: sum(matches(row, name) for row in snap.rows.values())
        for name, _label in FILTERS}
    snap.selection &= snap.rows.keys()
    if snap.active not in snap.rows:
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


_DIGITS = re.compile(r"([0-9]+)")


def _natural(row):
    # every second part is a number
    parts = _DIGITS.split(row.name.casefold())
    parts[1::2] = map(int, parts[1::2])
    return parts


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
            (row for row in snap.rows.values() if matches(row, s.filter)
             and all(word in row.name.casefold() for word in words)),
            key=_SORT_KEYS[s.sort])
        snap.visible_key = key
    return snap.visible


def register():
    bpy.utils.register_class(ATOMIC_PG_viewer)
    bpy.utils.register_class(AtomicViewerTree)
    bpy.types.WindowManager.atomic_viewer = bpy.props.PointerProperty(
        type=ATOMIC_PG_viewer)


def unregister():
    # don't leave a window with an undefined editor behind
    for area in viewer_areas():
        area.ui_type = 'ShaderNodeTree'
    snap.__init__()
    del bpy.types.WindowManager.atomic_viewer
    bpy.utils.unregister_class(AtomicViewerTree)
    bpy.utils.unregister_class(ATOMIC_PG_viewer)
