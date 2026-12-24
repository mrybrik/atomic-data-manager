# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""The main region of the viewer.

Everything is drawn from scratch on each redraw. Whatever can be clicked is
recorded as a Hit, which is all that events.py knows about the layout.
"""

from functools import cached_property
from typing import NamedTuple

import bpy

from .. import data
from . import draw
from . import meshes
from . import state
from . import thumbs


def _hex(value, alpha=1.0):
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (alpha,)


def _alpha(color, alpha):
    return color[:3] + (alpha,)


BACKGROUND = _hex("17181C")
SURFACE = _hex("1F2126")
CARD = _hex("262930")
CARD_HOVER = _hex("2F333C")
FIELD = _hex("121317")
STROKE = _hex("343842")
TEXT = _hex("ECEEF2")
TEXT_DIM = _hex("9BA1AE")
TEXT_FAINT = _hex("666C7A")
ACCENT = _hex("4FD1C5")
ON_ACCENT = _hex("0E2422")
WARNING = _hex("F5B342")
DANGER = _hex("F2706B")
INFO = _hex("74A9FF")

CATEGORY_COLORS = {
    "collections": _hex("F2C661"),
    "images": _hex("E88BC4"),
    "lights": _hex("FFE38A"),
    "materials": _hex("FF9670"),
    "meshes": _hex("A9C1CC"),
    "node_groups": _hex("7FD99A"),
    "particles": _hex("8FB4FF"),
    "textures": _hex("C6A2FF"),
    "worlds": _hex("62CDEB"),
}


class Hit(NamedTuple):
    rect: tuple
    action: str
    value: object = None
    hint: str = ""

    def contains(self, x, y):
        left, bottom, width, height = self.rect
        return left <= x < left + width and bottom <= y < bottom + height


# {pointer of the region: hits of the last redraw}, later ones are on top
_hits = {}
hover = {}   # {pointer of the region: (action, value)}
geometry = {}  # {pointer of the region: rectangle of the list}


def hit_at(region, x, y):
    for hit in reversed(_hits.get(region.as_pointer(), ())):
        if hit.contains(x, y):
            return hit
    return None


def _usable_width(area, region):
    # the sidebar may be drawn on top of the main region
    for other in area.regions:
        if other.type == 'UI' and other.width > 1:
            return max(min(region.width, other.x - region.x), 1)
    return region.width


def draw_tag(label, x, y, valid=True):
    """Draw what is being dragged next to the mouse."""
    scale = draw.ui_scale()
    size, height = round(12 * scale), round(26 * scale)
    width = draw.text_width(label, size) + 20 * scale
    left, bottom = round(x + 14 * scale), round(y - height - 8 * scale)
    if left + width > bpy.context.region.width:
        left = round(x - width - 8 * scale)
    bottom = max(bottom, 0)
    draw.shape((left, bottom, round(width), height),
               _alpha(BACKGROUND, 0.92), 7 * scale,
               ACCENT if valid else WARNING, max(scale, 1.0))
    draw.text(label, left + 10 * scale, bottom + height / 2, size,
              TEXT if valid else WARNING)


class Canvas:
    def __init__(self, area, region):
        self.region = region
        self.key = region.as_pointer()
        self.scale = draw.ui_scale()
        self.width = _usable_width(area, region)
        self.height = region.height
        self.hits = []
        self.hovered = hover.get(self.key)
        self.hint = ""
        self.settings = state.settings()
        self.category = state.category()

    @cached_property
    def items(self):
        # only needed until all thumbnails are made
        return state.items()

    def u(self, value):
        return round(value * self.scale)

    def hit(self, rect, action, value=None, hint=""):
        """Make a rectangle clickable. Return whether the mouse is on it."""
        self.hits.append(Hit(rect, action, value, hint))
        hovered = self.hovered == (action, value)
        if hovered and hint:
            self.hint = hint
        return hovered

    # -- widgets -----------------------------------------------------------

    def button_width(self, label, icon=None, compact=False):
        if compact or not label:
            return self.u(30)
        width = draw.text_width(label, self.u(12)) + self.u(24)
        return round(width + (self.u(20) if icon else 0))

    def button(self, x, y, label, action, value=None, icon=None,
               style='NORMAL', hint="", compact=False):
        """Draw a button that is vertically centered at y."""
        u = self.u
        width, height = self.button_width(label, icon, compact), u(28)
        rect = (x, y - height // 2, width, height)
        hovered = self.hit(rect, action, value, hint or label)

        fill, color, border = CARD, TEXT, STROKE
        if style == 'PRIMARY':
            fill, color, border = ACCENT, ON_ACCENT, None
        elif style == 'WARNING':
            fill, color, border = \
                _alpha(WARNING, 0.06), WARNING, _alpha(WARNING, 0.3)
        elif style == 'DANGER':
            fill, color, border = \
                _alpha(DANGER, 0.06), DANGER, _alpha(DANGER, 0.3)
        elif style == 'ACTIVE':
            fill, color, border = \
                _alpha(ACCENT, 0.09), ACCENT, _alpha(ACCENT, 0.4)
        if hovered:
            if style == 'NORMAL':
                fill = CARD_HOVER
            else:
                fill = tuple(min(c * 1.1, 1.0) for c in fill[:3]) + (
                    min(fill[3] * 1.8, 1.0),)
        draw.shape(rect, fill, u(7), border, max(self.scale, 1.0))

        if compact or not label:
            draw.icon(icon, x + width / 2, y, u(17), color)
        else:
            text_x = x + u(12)
            if icon:
                draw.icon(icon, x + u(18), y, u(16), color)
                text_x = x + u(31)
            draw.text(label, text_x, y, u(12), color)
        return width

    def badge(self, x, y, label, color, align='LEFT'):
        """Draw a small count. Return its width."""
        u = self.u
        width = max(round(draw.text_width(label, u(10))) + u(10), u(18))
        if align == 'RIGHT':
            x -= width
        draw.shape((x, y - u(8), width, u(16)), _alpha(color, 0.09), u(8))
        draw.text(label, x + width / 2, y, u(10), color, 'CENTER')
        return width

    # -- parts -------------------------------------------------------------

    def draw(self):
        u = self.u
        draw.begin()
        draw.shape((0, 0, self.region.width, self.height), BACKGROUND)
        self.hit((0, 0, self.width, self.height), 'BACKGROUND')

        nav = u(196) if self.width > u(700) else u(52)
        left, right = nav, self.width
        top = self.height
        header, bottom = u(104), u(46)

        # the list first, so that the bars cover what sticks out of it
        body = (left, bottom, right - left, top - header - bottom)
        if body[2] > u(60) and body[3] > u(20):
            geometry[self.key] = body
            draw.clip(body)
            self.draw_items(body)
            draw.clip()

        self.draw_header(left, top, right - left, header)
        self.draw_navigation(nav, top)
        self.draw_status(left, right - left, bottom)
        if state.snap.dragging:
            draw_tag(*state.snap.dragging)
        draw.end()
        _hits[self.key] = self.hits

    def draw_navigation(self, width, top):
        u = self.u
        compact = width < u(100)
        self.hit((0, 0, width, top), 'NONE')
        draw.shape((0, 0, width, top), SURFACE)
        draw.shape((width - 1, 0, 1, top), STROKE)

        y = top - u(30)
        draw.icon("atom", u(26), y, u(28), ACCENT)
        if not compact:
            draw.text("Atomic", u(48), y + u(7), u(14), TEXT)
            draw.text("Data Viewer", u(48), y - u(9), u(10.5), TEXT_FAINT)

        y = top - u(80)
        for category in data.VIEWER_CATEGORIES:
            active = category == self.category
            rect = (u(8), y - u(16), width - u(16), u(32))
            total = state.snap.totals.get(category.key, 0)
            unused = state.snap.unused.get(category.key, 0)
            hint = "{}: {} in total, {} unused".format(
                category.label, total, unused)
            hovered = self.hit(rect, 'CATEGORY', category.key, hint)
            if active:
                draw.shape(rect, CARD_HOVER, u(8))
                draw.shape((u(8), y - u(8), u(3), u(16)), ACCENT, u(2))
            elif hovered:
                draw.shape(rect, CARD, u(8))

            color = CATEGORY_COLORS[category.key]
            draw.icon(category.key, u(27), y, u(19),
                      color if active or hovered else _alpha(color, 0.75))
            if compact:
                if unused:
                    draw.shape((width - u(16), y + u(5), u(7), u(7)),
                               WARNING, u(4))
            else:
                draw.text(category.label, u(46), y, u(12.5),
                          TEXT if active or hovered else TEXT_DIM)
                x = width - u(16)
                if unused:
                    x -= self.badge(x, y, str(unused), WARNING, 'RIGHT')
                    x -= u(6)
                draw.text(str(total), x, y, u(11), TEXT_FAINT, 'RIGHT')
            y -= u(36)

        # what affects all categories
        entries = (
            ("Clean All", 'broom', "atomic.clean_viewer",
             "Remove the unused data-blocks of all categories"),
            ("Missing Files", 'warning', "atomic.detect_missing",
             "Find, reload or replace missing files"),
            ("Undo", 'undo', "atomic.undo", "Undo the last action"),
        )
        if y < u(36) * len(entries) + u(6):
            return  # no space left
        y = u(26) + u(34) * (len(entries) - 1)
        draw.shape((u(12), y + u(22), width - u(24), 1), STROKE)
        for label, icon, operator, hint in entries:
            rect = (u(8), y - u(15), width - u(16), u(30))
            hovered = self.hit(rect, 'OPERATOR', operator, hint)
            if hovered:
                draw.shape(rect, CARD, u(8))
            color = TEXT if hovered else TEXT_DIM
            draw.icon(icon, u(27), y, u(17), color)
            if not compact:
                draw.text(label, u(46), y, u(12), color)
            y -= u(34)

    def draw_header(self, left, top, width, height):
        u = self.u
        self.hit((left, top - height, width, height), 'NONE')
        draw.shape((left, top - height, width, height), BACKGROUND)
        draw.shape((left, top - height, width, 1), STROKE)
        right = left + width - u(16)
        key = self.category.key

        # title and actions
        y = top - u(30)
        compact = width < u(620)
        x = right
        singular = self.category.singular
        entries = [
            ("New", 'plus', 'PRIMARY', "atomic.viewer_add",
             "Add a new " + singular),
            ("Load" if key == "images" else "Append", 'import', 'NORMAL',
             "atomic.viewer_load_images" if key == "images" else "wm.append",
             "Load images from files" if key == "images"
             else "Append from another blend file"),
        ]
        unused = state.snap.unused.get(key, 0)
        if unused:
            entries.append((
                "Clean {} Unused".format(unused), 'broom', 'WARNING',
                "atomic.clean_" + key,
                "Remove the unused " + self.category.label.lower()))
        for label, icon, style, operator, hint in entries:
            x -= self.button_width(label, icon, compact)
            self.button(x, y, label, 'OPERATOR', operator, icon, style,
                        hint, compact)
            x -= u(8)

        size = u(19)
        title_x = left + u(18)
        title = draw.fit(self.category.label, size, x - title_x)
        draw.text(title, title_x, y, size, TEXT)
        count_x = title_x + draw.text_width(title, size) + u(10)
        count = str(state.snap.totals.get(key, 0))
        if count_x + u(30) < x:
            draw.text(count, count_x, y - u(1), u(13), TEXT_FAINT)

        # view options
        y = top - u(74)
        x = right
        grid = self.settings.layout == 'GRID'
        for label, icon, action, value, hint, active in (
            ("", 'refresh', 'OPERATOR', "atomic.viewer_refresh",
             "Refresh the list and the thumbnails", False),
            ("", 'sort', 'MENU', "ATOMIC_MT_viewer_sort", "Sort by {}".format(
                self.settings.sort.title()), False),
            ("", 'list', 'LAYOUT', 'LIST', "Show as list", not grid),
            ("", 'grid', 'LAYOUT', 'GRID',
             "Show as cards. Ctrl + wheel changes their size", grid),
        ):
            x -= u(30)
            self.button(x, y, label, action, value, icon,
                        'ACTIVE' if active else 'NORMAL', hint)
            x -= u(6)

        # search field
        search_width = min(u(230), max(x - left - u(24), u(60)))
        self.draw_search(left + u(16), y, search_width)

        # filters, as many as there is space for
        chip_x = left + u(16) + search_width + u(12)
        for name, label in state.FILTERS:
            if name == 'MISSING' and key != "images":
                continue
            number = state.snap.counts.get(name, 0)
            text = "{}  {}".format(label, number)
            chip = round(draw.text_width(text, u(11.5))) + u(20)
            if chip_x + chip > x:
                break
            active = self.settings.filter == name
            rect = (chip_x, y - u(13), chip, u(26))
            hovered = self.hit(
                rect, 'FILTER', name, "Show " + label.lower())
            if active:
                draw.shape(rect, _alpha(ACCENT, 0.09), u(13),
                           _alpha(ACCENT, 0.4), max(self.scale, 1.0))
            elif hovered:
                draw.shape(rect, CARD, u(13))
            color = ACCENT if active else TEXT if hovered else TEXT_DIM
            if number and not active and name in {'UNUSED', 'MISSING'}:
                color = WARNING if name == 'UNUSED' else DANGER
            draw.text(text, chip_x + u(10), y, u(11.5), color)
            chip_x += chip + u(2)

    def draw_search(self, x, y, width):
        u = self.u
        typing = state.snap.typing
        rect = (x, y - u(14), width, u(28))
        hovered = self.hit(rect, 'SEARCH', None, "Search by name (Ctrl F)")
        draw.shape(rect, FIELD, u(7),
                   ACCENT if typing else TEXT_FAINT if hovered else STROKE,
                   max(self.scale, 1.0))
        draw.icon("search", x + u(16), y, u(15),
                  ACCENT if typing else TEXT_FAINT)

        query = self.settings.search
        space = width - u(30) - u(28)
        text_x = x + u(29)
        # show the end of a long text, as that's where the cursor is
        shown = query
        while shown and draw.text_width(shown, u(12)) > space:
            shown = shown[1:]
        if shown:
            draw.text(shown, text_x, y, u(12), TEXT)
        elif not typing:
            draw.text(draw.fit("Search", u(12), space), text_x, y, u(12),
                      TEXT_FAINT)
        if typing:
            # measure without a trailing space, which has no width
            cursor = text_x + draw.text_width(shown + "|", u(12)) \
                - draw.text_width("|", u(12))
            draw.shape((round(cursor) + 1, y - u(8), max(u(1.5), 1), u(16)),
                       ACCENT)
        if query:
            rect = (x + width - u(26), y - u(12), u(24), u(24))
            hovered = self.hit(rect, 'CLEAR_SEARCH', None, "Clear the search")
            draw.icon("close", x + width - u(14), y, u(13),
                      TEXT if hovered else TEXT_FAINT)

    def draw_status(self, left, width, height):
        u = self.u
        self.hit((left, 0, width, height), 'NONE')
        draw.shape((left, 0, width, height), SURFACE)
        draw.shape((left, height - 1, width, 1), STROKE)
        y = height // 2
        right = left + width - u(12)
        count = len(state.snap.selection)

        if count:
            key = self.category.key
            entries = [
                ("Delete", 'trash', 'DANGER', "atomic.viewer_delete",
                 "Remove the selected data-blocks (X)"),
                ("Objects", 'users', 'NORMAL', "atomic.viewer_select_users",
                 "Select the objects that use this"),
                ("Fake User", 'shield', 'NORMAL', "atomic.viewer_fake_user",
                 "Keep even without users (F)"),
                ("Replace", 'replace', 'NORMAL', "atomic.viewer_replace",
                 "Use another data-block instead"),
                ("Duplicate", 'duplicate', 'NORMAL',
                 "atomic.viewer_duplicate", "Duplicate (Shift D)"),
                ("Rename", 'rename', 'NORMAL', "atomic.viewer_rename",
                 "Rename (F2 or double click)"),
            ]
            if key == "collections":
                entries = [e for e in entries
                           if e[0] not in {"Replace", "Fake User"}]
            total = sum(self.button_width(e[0], e[1]) + u(6) for e in entries)
            compact = total > width - u(130)
            x = right
            for label, icon, style, operator, hint in entries:
                x -= self.button_width(label, icon, compact)
                self.button(x, y, label, 'OPERATOR', operator, icon, style,
                            hint, compact)
                x -= u(6)
            right = x

        if self.hint:
            message, color = self.hint, TEXT_DIM
        elif count:
            message, color = "{} selected".format(count), TEXT
        else:
            shown = len(state.visible())
            message = "{} of {} shown".format(shown, len(state.snap.rows))
            color = TEXT_FAINT
        draw.text(draw.fit(message, u(11.5), right - left - u(24)),
                  left + u(18), y, u(11.5), color)

    # -- items -------------------------------------------------------------

    def draw_items(self, body):
        rows = state.visible()
        if not rows:
            state.snap.scroll = state.snap.scroll_max = 0.0
            self.draw_empty(body)
            return

        u = self.u
        left, bottom, width, height = body
        margin, bar = u(16), u(12)
        inner = width - margin - max(margin, bar + u(4))

        if self.settings.layout == 'GRID':
            gap = u(12)
            wanted = u(self.settings.card_size)
            columns = max((inner + gap) // (wanted + gap), 1)
            cell_width = (inner - gap * (columns - 1)) // columns
            # don't stretch a few cards over the whole width
            cell_width = min(cell_width, round(wanted * 1.35))
            cell_height = cell_width * 3 // 4 + u(48)
        else:
            columns, gap = 1, u(4)
            cell_width, cell_height = inner, u(38)

        state.snap.columns = columns
        lines = -(-len(rows) // columns)
        step = cell_height + gap
        content = lines * step - gap + 2 * margin
        state.snap.scroll_max = max(content - height, 0)

        if state.snap.reveal:
            index = next((i for i, row in enumerate(rows)
                          if row.uid == state.snap.reveal), None)
            if index is not None:
                line = index // columns
                state.snap.scroll = min(
                    state.snap.scroll, line * step)
                state.snap.scroll = max(
                    state.snap.scroll,
                    line * step + cell_height + 2 * margin - height)
            state.snap.reveal = 0
        state.snap.scroll = min(
            max(state.snap.scroll, 0), state.snap.scroll_max)

        top = bottom + height - margin + round(state.snap.scroll)
        first = max(int((state.snap.scroll - margin) // step), 0)
        last = min(int((state.snap.scroll + height) // step) + 1, lines)
        draw_cell = self.draw_card if self.settings.layout == 'GRID' \
            else self.draw_line
        for index in range(first * columns, min(last * columns, len(rows))):
            line, column = divmod(index, columns)
            draw_cell(
                (left + margin + column * (cell_width + gap),
                 top - line * step - cell_height, cell_width, cell_height),
                rows[index])

        if state.snap.scroll_max:
            track = height - u(8)
            size = max(track * height / content, u(28))
            position = (track - size) * \
                state.snap.scroll / state.snap.scroll_max
            rect = (left + width - bar, bottom + height - u(4) - position
                    - size, u(6), size)
            hovered = self.hit(
                (left + width - bar - u(2), bottom, bar + u(2), height),
                'SCROLLBAR')
            draw.shape(rect, TEXT_FAINT if hovered else STROKE, u(3))

    def draw_empty(self, body):
        u = self.u
        x = body[0] + body[2] / 2
        y = body[1] + body[3] / 2
        label = self.category.label.lower()
        if state.snap.rows:
            message = "No {} match the search and filter".format(label)
            detail = "Clear them to see all {}".format(len(state.snap.rows))
        else:
            message = "There are no {}".format(label)
            detail = "Add one with New, or load it from a file"
        draw.icon("empty", x, y + u(34), u(52), STROKE)
        size = body[2] - u(20)
        draw.text(draw.fit(message, u(14), size), x, y - u(12), u(14),
                  TEXT_DIM, 'CENTER')
        draw.text(draw.fit(detail, u(11.5), size), x, y - u(34), u(11.5),
                  TEXT_FAINT, 'CENTER')

    def draw_thumbnail(self, rect, uid, radius):
        key = self.category.key
        color = CATEGORY_COLORS[key]
        texture, is_known = thumbs.get(uid)
        if texture:
            draw.shape(rect, FIELD, radius)
            draw.picture(rect, texture, radius)
            return

        item = self.items.get(uid)
        if item is None:
            state.snap.token = None  # removed since the last scan
            return
        if not is_known:
            thumbs.request(item)
        if key == "materials":
            draw.shape(rect, FIELD, radius)
            draw.shape(rect, material_color(item), radius, mode=draw.SPHERE)
        elif key == "worlds":
            draw.shape(rect, world_color(item), radius, mode=draw.SKY)
        else:
            if key == "lights":
                color = tuple(item.color) + (1.0,)
            draw.shape(rect, _alpha(color, 0.03), radius)
            draw.icon(key, rect[0] + rect[2] / 2, rect[1] + rect[3] / 2,
                      min(rect[2], rect[3]) * 0.5, _alpha(color, 0.9))

    def item_hint(self, row):
        if self.category.key in {"materials", "meshes"}:
            return row.name + "   \u2014   drag it to the 3D View"
        return row.name

    def states(self, row):
        """Icons and colors of what is special about a data-block."""
        if row.missing:
            yield 'warning', DANGER
        if row.linked:
            yield 'link', INFO
        if row.asset:
            yield 'asset', CATEGORY_COLORS["textures"]
        if row.fake:
            yield 'shield', ACCENT

    def draw_card(self, rect, row):
        u = self.u
        x, y, width, height = rect
        selected = row.uid in state.snap.selection
        hovered = self.hit(rect, 'ITEM', row.uid, self.item_hint(row))
        line = max(self.scale, 1.0)
        draw.shape(rect, CARD_HOVER if hovered or selected else CARD, u(10),
                   ACCENT if selected else STROKE,
                   line * 2 if selected else line)

        pad = u(6)
        picture = (x + pad, y + u(48), width - 2 * pad, height - u(48) - pad)
        self.draw_thumbnail(picture, row.uid, u(6))

        # states on the picture
        icon_x = x + width - pad - u(15)
        for icon, color in self.states(row):
            draw.shape((icon_x - u(11), y + height - pad - u(26), u(22),
                        u(22)), _alpha(BACKGROUND, 0.82), u(11))
            draw.icon(icon, icon_x, y + height - pad - u(15), u(14), color)
            icon_x -= u(25)

        space = width - u(20)
        draw.text(draw.fit(row.name, u(12), space), x + u(10), y + u(33),
                  u(12), TEXT)
        if row.unused:
            used = self.badge(x + width - u(9), y + u(15), "Unused",
                              WARNING, 'RIGHT')
        else:
            label = str(row.users)
            draw.text(label, x + width - u(11), y + u(15), u(10.5),
                      TEXT_DIM, 'RIGHT')
            used = draw.text_width(label, u(10.5)) + u(18)
            draw.icon("users", x + width - used, y + u(15), u(12),
                      TEXT_FAINT)
            used += u(6)
        draw.text(draw.fit(row.info, u(10.5), space - used), x + u(10),
                  y + u(15), u(10.5), TEXT_FAINT)

    def draw_line(self, rect, row):
        u = self.u
        x, y, width, height = rect
        middle = y + height / 2
        selected = row.uid in state.snap.selection
        hovered = self.hit(rect, 'ITEM', row.uid, self.item_hint(row))
        line = max(self.scale, 1.0)
        draw.shape(rect, CARD_HOVER if hovered or selected else CARD, u(8),
                   ACCENT if selected else None, line * 1.5)
        size = height - u(8)
        self.draw_thumbnail((x + u(5), y + u(4), size * 4 // 3, size),
                            row.uid, u(4))

        right = x + width - u(12)
        if row.unused:
            self.badge(right, middle, "Unused", WARNING, 'RIGHT')
        else:
            draw.text("{} user{}".format(
                row.users, "" if row.users == 1 else "s"),
                right, middle, u(11), TEXT_DIM, 'RIGHT')
        right -= u(66)
        for icon, color in self.states(row):
            draw.icon(icon, right - u(8), middle, u(15), color)
            right -= u(20)

        name_x = x + u(5) + size * 4 // 3 + u(12)
        space = right - name_x - u(8)
        info_width = min(u(170), space * 0.4)
        draw.text(draw.fit(row.name, u(12.5), space - info_width - u(8)),
                  name_x, middle, u(12.5), TEXT)
        draw.text(draw.fit(row.info, u(11), info_width),
                  name_x + space - info_width, middle, u(11), TEXT_FAINT)


# -- colors of data-blocks without a thumbnail -----------------------------

def _to_srgb(color):
    return tuple(
        min(12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055,
            1.0) for c in (max(c, 0.0) for c in color[:3])) + (1.0,)


def _node_color(item, node_type, socket):
    if not item.node_tree:
        return None
    for node in item.node_tree.nodes:
        if node.type == node_type and not node.inputs[socket].is_linked:
            return node.inputs[socket].default_value[:]
    return None


def material_color(material):
    return _to_srgb(
        _node_color(material, 'BSDF_PRINCIPLED', "Base Color")
        or material.diffuse_color)


def world_color(world):
    return _to_srgb(
        _node_color(world, 'BACKGROUND', "Color") or world.color)


# -- draw handler ----------------------------------------------------------

def _redraw_soon():
    if not bpy.app.timers.is_registered(state.tag_redraw):
        bpy.app.timers.register(state.tag_redraw, first_interval=0.01)


def _draw():
    context = bpy.context
    if not state.is_viewer(context.area):
        return
    if state.snap.token is None:
        state.refresh()
    Canvas(context.area, context.region).draw()
    if thumbs.make_requested() or draw.is_incomplete():
        _redraw_soon()


_handler = None


def register():
    global _handler
    if not bpy.app.background:
        _handler = bpy.types.SpaceNodeEditor.draw_handler_add(
            _draw, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global _handler
    if _handler:
        bpy.types.SpaceNodeEditor.draw_handler_remove(_handler, 'WINDOW')
        _handler = None
    if bpy.app.timers.is_registered(state.tag_redraw):
        bpy.app.timers.unregister(state.tag_redraw)
    _hits.clear()
    hover.clear()
    geometry.clear()
    draw.free()
    meshes.free()
